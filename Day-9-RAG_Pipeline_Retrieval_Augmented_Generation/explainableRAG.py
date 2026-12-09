from pathlib import Path

from dotenv import load_dotenv

from langchain_community.document_loaders import PyPDFLoader
from langchain_chroma import Chroma
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import PromptTemplate
from langchain_groq import ChatGroq
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

load_dotenv()

pdf_path = Path(__file__).with_name("Nikhil Jagtap - Oct 2026.pdf")
loader = PyPDFLoader(str(pdf_path))
documents = loader.load()

text_splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=100)

chunks = text_splitter.split_documents(documents) 

embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")

vectorstore = Chroma.from_documents(
    documents=chunks,
    embedding=embeddings,
    collection_name="source-aware-rag",
)

query = "what is the audit report about?"

retrived_docs = vectorstore.similarity_search(query=query, k=3)

context_text = ""

sources=[]

for i, doc in enumerate(retrived_docs):
   page=doc.metadata.get("page", "N/A")
   source=doc.metadata.get("source", "PDF")

   context_text += f"\n Chunk {i+1}: \n{doc.page_content}\n"

   sources.append({
      "Chunk": i+1,
      "Page": page,
      "Source": source,
      "Content": doc.page_content
   })

   llm = ChatGroq(
      model="llama-3.3-70b-versatile"
      )

   prompt=PromptTemplate(
      template="""Answers the question based on the context below. Also provide the actual chunk during retrival along with the page number 
      of the document where i can find that chunk. If the answer 
      is not found in the context, say I don't know.
      
        Context: {context}

        Question: {question}

      """,

        input_variables=["context", "question"]
   )

   parser = StrOutputParser()

   chain = prompt | llm | parser

   answer = chain.invoke({"context": context_text, "question": query})

   print("Answer:", answer)

   for src in sources:
      print(f"Chunk {src['Chunk']} (Page {src['Page']}): {src['Content']}")
      print("--------------------------------------------------")