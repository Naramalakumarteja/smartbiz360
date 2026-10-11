"""Run from any directory; optional --output saves JSON results."""
import sys, os
from pathlib import Path
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
os.chdir(root)
from ml.pipeline import main
if __name__ == '__main__':
    sys.argv.insert(1, 'evaluate')
    main()
