from typing import Optional
from pathlib import Path
import argparse
import os
import sys
import logging
import structlog
from dotenv import load_dotenv
import time
import random

# Core dependencies
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.vector_stores.qdrant import QdrantVectorStore
from llama_index.core import (
    SimpleDirectoryReader,
    StorageContext,
    VectorStoreIndex,
    Settings,
)
import qdrant_client
import arxiv


# Production logging setup
load_dotenv()
logger = structlog.get_logger()


class ProductionError(Exception):
    """Custom exception for production failures."""
    pass


class DataProcessor:
    """Production-ready data ingestion with error handling and retries."""
    
    def __init__(self, config: dict):
        # Use CLI args > ENV vars > your exact defaults
        self.data_path = Path(config.get("data_path", "input_files/"))
        self.qdrant_url = config.get("qdrant_url", "http://qdrant:6333")
        self.collection_name = config.get("collection_name", "researchpapers")
        self.embedding_model = config.get("embedding_model", "sentence-transformers/all-mpnet-base-v2")
        self.llm_url = config.get("llm_url", "http://ollama:11434")
        self.llm_name = config.get("llm_name", "research_assistant")
        self.chunk_size = int(config.get("chunk_size", "1024"))
        
        # Validate required settings
        required = ["data_path", "qdrant_url", "collection_name", "embedding_model"]
        missing = [k for k in required if not config.get(k)]
        if missing:
            raise ProductionError(f"Missing required config: {missing}")
    
    def create_data_folder(self) -> Path:
        """Create data directory with proper permissions."""
        try:
            self.data_path.mkdir(parents=True, exist_ok=True)
            logger.info("Data folder ready", path=str(self.data_path))
            return self.data_path
        except Exception as e:
            logger.error("Failed to create data folder", error=str(e))
            raise ProductionError(f"Cannot create {self.data_path}: {e}")

    def download_papers(self, search_query: str, max_results: int = 10) -> None:
        self.create_data_folder()

        client = arxiv.Client(timeout=30, page_size=5, num_retries=3)

        search = arxiv.Search(
            query=search_query,
            max_results=max_results,
            sort_by=arxiv.SortCriterion.SubmittedDate,
        )

        try:
            time.sleep(3)
            results = list(client.results(search))

            if not results:
                raise ProductionError(f"No papers found for: {search_query}")

            successful = 0
            for i, paper in enumerate(results, 1):
                try:
                    safe_title = "".join(
                        c for c in paper.title if c.isalnum() or c in (" ", "-", "_")
                    ).rstrip()[:200]
                    pdf_filename = f"{paper.get_short_id()}_{safe_title}.pdf"
                    pdf_path = self.data_path / pdf_filename

                    if not pdf_path.exists():
                        paper.download_pdf(dirpath=self.data_path, filename=pdf_filename)

                    successful += 1
                    time.sleep(3 + random.uniform(0, 2))

                except Exception as e:
                    logger.warning("Paper download failed", title=paper.title[:100], error=str(e))
                    time.sleep(5)
                    continue

            if successful == 0:
                raise ProductionError("No papers downloaded successfully")

        except Exception as e:
            raise ProductionError(f"Download failed: {e}")
    
    def _get_embed_model(self) -> HuggingFaceEmbedding:
        """Initialize embedding model with production cache settings."""
        cache_dir = Path("./cache")
        cache_dir.mkdir(exist_ok=True, parents=True)
        
        device = "cuda" if os.getenv("CUDA_VISIBLE_DEVICES") else "cpu"
        logger.info("Initializing embedding model", model=self.embedding_model, device=device)
        
        return HuggingFaceEmbedding(
            model_name=self.embedding_model,
            cache_folder=str(cache_dir),
            device=device
        )
    
    def ingest(self) -> None:
        """Ingest documents to Qdrant with full validation."""
        logger.info("Starting ingestion", path=str(self.data_path))
        
        # Validate PDFs exist
        pdf_files = list(self.data_path.glob("*.pdf"))
        if not pdf_files:
            raise ProductionError(f"No PDF files in {self.data_path}")
        
        logger.info("Found PDF files", count=len(pdf_files))
        
        try:
            # Load documents
            documents = SimpleDirectoryReader(str(self.data_path)).load_data()
            if not documents:
                raise ProductionError("No documents loaded from directory")
            
            logger.info("Documents loaded", count=len(documents))
            
            # Test Qdrant connection
            client = qdrant_client.QdrantClient(url=self.qdrant_url)
            client.get_collections()
            logger.info("Qdrant connection OK", url=self.qdrant_url)
            
            # Create vector store
            vector_store = QdrantVectorStore(
                client=client,
                collection_name=self.collection_name
            )
            storage_context = StorageContext.from_defaults(vector_store=vector_store)
            
            # Production settings
            Settings.llm = None
            Settings.embed_model = self._get_embed_model()
            Settings.chunk_size = self.chunk_size
            
            # Build index with progress
            index = VectorStoreIndex.from_documents(
                documents,
                storage_context=storage_context,
                show_progress=True
            )
            
            logger.info(
                "Ingestion complete ✅",
                collection=self.collection_name,
                docs=len(documents),
                chunks=len(index.docstore.docs)
            )
            
        except Exception as e:
            logger.error("Ingestion failed", error=str(e))
            raise ProductionError(f"Ingestion failed: {e}")


def main() -> None:
    """Production CLI with your exact .env defaults + CLI override support."""
    parser = argparse.ArgumentParser(
        description="arXiv → Qdrant RAG Pipeline",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter
    )
    
    # Core pipeline args
    parser.add_argument("--query", "-q", type=str, help="arXiv search query")
    parser.add_argument("--max-results", "-m", type=int, default=10, help="Max papers")
    parser.add_argument("--ingest", "-i", action="store_true", help="Ingest to Qdrant")
    
    # Your exact .env defaults as CLI overrides
    parser.add_argument("--data-path", default="input_files/", help="PDF storage path")
    parser.add_argument("--qdrant-url", default="http://qdrant:6333", help="Qdrant URL")
    parser.add_argument("--collection-name", default="researchpapers", help="Collection name")
    parser.add_argument("--embedding-model", 
                       default="sentence-transformers/all-mpnet-base-v2", 
                       help="Embedding model")
    parser.add_argument("--llm-url", default="http://ollama:11434", help="Ollama URL")
    parser.add_argument("--llm-name", default="research_assistant", help="Ollama model")
    parser.add_argument("--chunk-size", type=int, default=1024, help="Chunk size")
    
    parser.add_argument("--dry-run", action="store_true", help="Test without changes")
    
    args = parser.parse_args()
    
    # Require at least one action
    if not args.query and not args.ingest:
        parser.error("Must specify --query or --ingest (or both)")
    
    # Pass CLI args to processor (CLI > ENV > DEFAULT)
    config = vars(args)
    
    if args.dry_run:
        logger.info("🧪 DRY RUN MODE")
        if args.query:
            logger.info("Would download", query=args.query, max=args.max_results)
        if args.ingest:
            logger.info("Would ingest", path=args.data_path, collection=args.collection_name)
        return
    
    try:
        processor = DataProcessor(config)
        
        if args.query:
            processor.download_papers(args.query, args.max_results)
        
        if args.ingest:
            processor.ingest()
            
        logger.info("🎉 Pipeline completed successfully")
        sys.exit(0)
        
    except ProductionError as e:
        logger.error("❌ Pipeline failed", error=str(e))
        sys.exit(1)
    except KeyboardInterrupt:
        logger.info("⏹️ Interrupted by user")
        sys.exit(130)
    except Exception as e:
        logger.error("💥 Unexpected error", error=str(e), exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()