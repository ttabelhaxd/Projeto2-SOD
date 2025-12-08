"""E-Procurement Data Pipeline - Main Entry Point"""

from config import ensure_directories
from src.utils.logger import setup_logger


def main():
    """Main entry point for the E-Procurement pipeline"""

    # Set up logging
    logger = setup_logger("main", level="INFO")
    logger.info("E-Procurement Pipeline Starting...")

    # Ensure all directories exist
    logger.info("Creating directory structure...")
    ensure_directories()
    logger.info("Directory structure ready")

    logger.info("Pipeline setup complete. Ready to start data ingestion!")
    logger.info("Next step: Implement data source scrapers in src/bronze/")


if __name__ == "__main__":
    main()
