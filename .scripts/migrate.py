"""
Alembic migration helper scripts

Usage:
    # Create a new migration (auto-detect changes)
    python migrate.py revision --autogenerate -m "description"

    # Apply all pending migrations
    python migrate.py upgrade

    # Rollback last migration
    python migrate.py downgrade

    # Show current migration status
    python migrate.py current

    # Show migration history
    python migrate.py history
"""

import sys
from pathlib import Path

# Import alembic CLI
from alembic.config import main

# Add backend directory to Python path
root_dir = Path(__file__).resolve().parent.parent
backend_dir = root_dir / "backend"
sys.path.insert(0, str(backend_dir))

if __name__ == "__main__":
    # Pass all arguments to alembic
    sys.argv[0] = "alembic"
    main()
