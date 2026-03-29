"""Allow running as: python -m rfc5545_validator"""
import sys
from .cli import main

sys.exit(main())
