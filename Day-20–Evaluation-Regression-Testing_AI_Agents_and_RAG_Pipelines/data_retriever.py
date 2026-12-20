# Test the RAG pipeline
from rag_pipeline import RAGPipeline

if __name__ == "__main__":
    # Example query
    rag = RAGPipeline()
    test_question = "What is RAG and how does it work?"
    result = rag.query(test_question)

    print("Question:", result["question"])
    print("\n" + "="*50)
    print("\nRetrieved Contexts:")
    for i, ctx in enumerate(result["contexts"], 1):
        print(f"\n--- Context {i} ---")
        print(ctx[:300] + "...")
    print("\n" + "="*50)
    print("\nAnswer:")
    print(result["answer"])