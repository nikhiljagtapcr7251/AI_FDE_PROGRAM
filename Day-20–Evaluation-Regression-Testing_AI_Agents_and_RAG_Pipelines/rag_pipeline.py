# Core imports
import os
from pathlib import Path
from typing import List, Dict, Any

# LangChain
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_chroma import Chroma
from langchain_ollama import ChatOllama, OllamaEmbeddings
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

# Model Configuration
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
EMBEDDING_MODEL = os.getenv("OLLAMA_EMBEDDING_MODEL", "embeddinggemma:latest")
LLM_MODEL = os.getenv("OLLAMA_MODEL", "gemma4:latest")

# RAG Configuration
CHUNK_SIZE = 500
CHUNK_OVERLAP = 50
TOP_K = 4
COLLECTION_NAME = "rag_demo"
# Keep Ollama vectors separate from stores with different embedding dimensions.
CHROMA_PERSIST_DIRECTORY = os.getenv(
    "CHROMA_PERSIST_DIRECTORY", "./chroma_db_ollama"
)

class RAGPipeline:
    """
    Production-grade RAG Pipeline with ChromaDB
    """
    
    def __init__(
        self,
        embedding_model: str = EMBEDDING_MODEL,
        llm_model: str = LLM_MODEL,
        chunk_size: int = CHUNK_SIZE,
        chunk_overlap: int = CHUNK_OVERLAP,
        top_k: int = TOP_K
    ):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.top_k = top_k
        self.collection_name = COLLECTION_NAME
        
        # Initialize components
        self.embeddings = OllamaEmbeddings(
            model=embedding_model,
            base_url=OLLAMA_BASE_URL,
        )
        self.llm = ChatOllama(
            model=llm_model,
            temperature=0,
            base_url=OLLAMA_BASE_URL,
        )
        
        # Text splitter
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=["\n\n", "\n", ". ", " ", ""]
        )
        
        # Vector store (initialized when documents are loaded)
        self.vectorstore = None
        self.retriever = None
        
        print("RAG Pipeline initialized")
        print(f"   - Embedding Model: {embedding_model}")
        print(f"   - LLM Model: {llm_model}")
        print(f"   - Chunk Size: {chunk_size}")
        print(f"   - Top-K: {top_k}")
    
    def load_documents(self, documents: List[Dict[str, str]]) -> int:
        """
        Load documents into the vector store
        """
        # Convert to LangChain documents
        docs = []
        for doc in documents:
            docs.append(Document(
                page_content=doc["content"].strip(),
                metadata={"title": doc["title"]}
            ))
        
        # Split documents
        splits = self.text_splitter.split_documents(docs)
        print(f"Split {len(docs)} documents into {len(splits)} chunks")
        
        # Create vector store
        self.vectorstore = Chroma.from_documents(
            documents=splits,
            embedding=self.embeddings,
            collection_name=self.collection_name,
            persist_directory=CHROMA_PERSIST_DIRECTORY,
        )
        
        # Create retriever
        self.retriever = self.vectorstore.as_retriever(
            search_type="similarity",
            search_kwargs={"k": self.top_k}
        )
        
        print(f"Vector store created with {len(splits)} chunks")
        return len(splits)
    
    def retrieve(
        self,
        query: str,
        persist_directory: str = CHROMA_PERSIST_DIRECTORY,
    ) -> List[str]:
        """
        Load retriever directly from persistent ChromaDB path
        Useful for reusing previously created vector stores without reloading documents
        """
        self.vectorstore = Chroma(
            collection_name=COLLECTION_NAME,
            embedding_function=self.embeddings,
            persist_directory=persist_directory,
        )

        # Create retriever from existing vector store
        self.retriever = self.vectorstore.as_retriever(
            search_type="similarity",
            search_kwargs={"k": self.top_k}
        )

        docs = self.retriever.invoke(query)
        return [doc.page_content for doc in docs]
    
    def generate(self, query: str, contexts: List[str]) -> str:
        """
        Generate an answer using the LLM with retrieved context
        """
        # Create prompt
        prompt_template = ChatPromptTemplate.from_template("""
You are a helpful AI assistant. Answer the question based ONLY on the provided context.
If the context doesn't contain enough information, say "I don't have enough information to answer this question."

Context:
{context}

Question: {question}

Answer:""")
        
        # Format context
        context_str = "\n\n---\n\n".join(contexts)
        
        # Generate response
        chain = prompt_template | self.llm | StrOutputParser()
        response = chain.invoke({"context": context_str, "question": query})
        
        return response
    
    def query(self, question: str) -> Dict[str, Any]:
        """
        Full RAG pipeline: retrieve + generate
        Returns dict with question, contexts, and answer for RAGAS evaluation
        """
        contexts = self.retrieve(question)
        answer = self.generate(question, contexts)
        
        return {
            "question": question,
            "contexts": contexts,
            "answer": answer
        }

