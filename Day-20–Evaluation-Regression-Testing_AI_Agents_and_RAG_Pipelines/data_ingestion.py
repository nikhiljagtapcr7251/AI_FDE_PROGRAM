# Initialize the RAG pipeline
import atexit
import sys

from data.sample_data import SAMPLE_DOCUMENTS
from rag_pipeline import RAGPipeline


def cleanup_on_exit():
    """Clean up multiprocess resources to avoid traceback on exit"""
    try:
        import multiprocess
        if hasattr(multiprocess, 'resource_tracker'):
            multiprocess.resource_tracker._cleanup()
    except:
        pass


atexit.register(cleanup_on_exit)


if __name__ == "__main__":
    # Example query
    rag = RAGPipeline()
    rag.load_documents(SAMPLE_DOCUMENTS)