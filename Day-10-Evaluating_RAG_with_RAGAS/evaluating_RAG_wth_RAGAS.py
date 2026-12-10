import argparse
import asyncio
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_core.output_parsers import StrOutputParser
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import ChatOllama, OllamaEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from openai import AsyncOpenAI
from pypdf import PdfReader
from ragas.embeddings.base import embedding_factory
from ragas.llms import llm_factory
from ragas.metrics.collections import (
    AnswerRelevancy,
    ContextPrecision,
    ContextRecall,
    Faithfulness,
)

ROOT = Path(__file__).resolve().parents[1]
PDF_PATH = Path(__file__).with_name(
    "Spring_Boot_Microservices_Real_World_Interview_QA.pdf"
)
GOLDEN_QUESTIONS_PATH = Path(__file__).with_name("golden_questions.json")
DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434"
DEFAULT_OLLAMA_MODEL = "gemma4:latest"
DEFAULT_OLLAMA_EMBEDDING_MODEL = "embeddinggemma:latest"


def load_golden_questions():
    with GOLDEN_QUESTIONS_PATH.open(encoding="utf-8") as file:
        questions = json.load(file)
    if not questions:
        raise ValueError(f"No golden questions found in {GOLDEN_QUESTIONS_PATH}")
    return questions


def build_rag_chain(model, embedding_model, base_url):
    documents = []
    for page_number, page in enumerate(PdfReader(str(PDF_PATH)).pages):
        page_content = page.extract_text() or ""
        if page_content.strip():
            documents.append(
                Document(
                    page_content=page_content,
                    metadata={"source": str(PDF_PATH), "page": page_number},
                )
            )
    if not documents:
        raise ValueError(f"No extractable text found in {PDF_PATH}")

    chunks = RecursiveCharacterTextSplitter(
        chunk_size=700, chunk_overlap=100
    ).split_documents(documents)
    embeddings = OllamaEmbeddings(model=embedding_model, base_url=base_url)
    vectorstore = Chroma.from_documents(
        documents=chunks,
        embedding=embeddings,
        collection_name="spring-boot-ragas-evaluation",
    )

    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "Answer only from the provided PDF context. If the context does not "
                "contain the answer, say you do not know. Keep the answer concise "
                "and cite the PDF page numbers shown in the context.",
            ),
            ("human", "Context:\n{context}\n\nQuestion: {question}"),
        ]
    )
    chain = prompt | ChatOllama(
        model=model, base_url=base_url, temperature=0
    ) | StrOutputParser()
    return vectorstore, chain


def evaluate_answers(rows, model, embedding_model, base_url):
    client = AsyncOpenAI(
        api_key="ollama",
        base_url=f"{base_url}/v1",
    )
    ragas_llm = llm_factory(
        model,
        provider="openai",
        client=client,
        # RAGAS's default can truncate structured output from this local model.
        max_tokens=2048,
    )
    ragas_embeddings = embedding_factory(
        provider="openai",
        model=embedding_model,
        client=client,
    )
    metrics = [
        ContextPrecision(llm=ragas_llm),
        ContextRecall(llm=ragas_llm),
        AnswerRelevancy(llm=ragas_llm, embeddings=ragas_embeddings),
        Faithfulness(llm=ragas_llm),
    ]
    context_precision, context_recall, answer_relevancy, faithfulness = metrics

    async def score_rows():
        scores = []
        for row in rows:
            print(f"Scoring {row['id']} with context precision...", flush=True)
            precision = await context_precision.ascore(
                user_input=row["user_input"],
                retrieved_contexts=row["retrieved_contexts"],
                reference=row["reference"],
            )
            print(f"Scoring {row['id']} with context recall...", flush=True)
            recall = await context_recall.ascore(
                user_input=row["user_input"],
                retrieved_contexts=row["retrieved_contexts"],
                reference=row["reference"],
            )
            print(f"Scoring {row['id']} with answer relevancy...", flush=True)
            relevancy = await answer_relevancy.ascore(
                user_input=row["user_input"],
                response=row["response"],
            )
            print(f"Scoring {row['id']} with faithfulness...", flush=True)
            faithfulness_score = await faithfulness.ascore(
                user_input=row["user_input"],
                response=row["response"],
                retrieved_contexts=row["retrieved_contexts"],
            )
            scores.append(
                {
                    "id": row["id"],
                    "context_precision": precision.value,
                    "context_recall": recall.value,
                    "answer_relevancy": relevancy.value,
                    "faithfulness": faithfulness_score.value,
                }
            )
        return scores

    return asyncio.run(score_rows())


def main():
    parser = argparse.ArgumentParser(
        description="Build a local PDF RAG pipeline and evaluate it with RAGAS."
    )
    parser.add_argument(
        "--limit",
        type=int,
        help="Evaluate only the first N golden questions (useful for a quick run).",
    )
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be greater than zero")
    if not PDF_PATH.is_file():
        raise FileNotFoundError(f"Knowledge-source PDF not found: {PDF_PATH}")

    load_dotenv(ROOT / ".env")
    base_url = os.getenv("OLLAMA_BASE_URL", DEFAULT_OLLAMA_BASE_URL).rstrip("/")
    model = os.getenv("OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL)
    embedding_model = os.getenv(
        "OLLAMA_EMBEDDING_MODEL", DEFAULT_OLLAMA_EMBEDDING_MODEL
    )

    golden_questions = load_golden_questions()
    if args.limit is not None:
        golden_questions = golden_questions[: args.limit]

    print(
        f"Using local Ollama at {base_url} with model {model}; "
        "RAGAS evaluation and embeddings also run locally."
    )
    vectorstore, rag_chain = build_rag_chain(model, embedding_model, base_url)
    evaluation_rows = []
    for item in golden_questions:
        retrieved_docs = vectorstore.similarity_search(item["question"], k=4)
        retrieved_contexts = [
            f"[PDF page {doc.metadata.get('page', 0) + 1}]\n{doc.page_content}"
            for doc in retrieved_docs
        ]
        answer = rag_chain.invoke(
            {
                "context": "\n\n".join(retrieved_contexts),
                "question": item["question"],
            }
        )
        evaluation_rows.append(
            {
                "id": item["id"],
                "user_input": item["question"],
                "retrieved_contexts": retrieved_contexts,
                "response": answer,
                "reference": item["reference_answer"],
            }
        )
        print(f"\n{item['id']}: {item['question']}")
        print(f"Reference PDF pages: {item['source_pages']}")
        print(f"Answer: {answer}")

    results = evaluate_answers(evaluation_rows, model, embedding_model, base_url)
    print("\nRAGAS evaluation results:")
    metric_names = (
        "context_precision",
        "context_recall",
        "answer_relevancy",
        "faithfulness",
    )
    for row in results:
        print(
            f"{row['id']}: "
            + ", ".join(f"{name}={row[name]:.3f}" for name in metric_names)
        )
    print(
        "Average: "
        + ", ".join(
            f"{name}={sum(row[name] for row in results) / len(results):.3f}"
            for name in metric_names
        )
    )


if __name__ == "__main__":
    main()