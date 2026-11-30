"""Train or score the separate, synthetic supervised baseline."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.ml.supervised import predict, train  # noqa: E402


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    training = commands.add_parser('train')
    training.add_argument('--pack', type=Path, default=root / 'data/synthetic_10000')
    training.add_argument('--output', type=Path, default=root / '.local/fraud-classifier')
    scoring = commands.add_parser('predict')
    scoring.add_argument('--model', type=Path, default=root / '.local/fraud-classifier/model.json')
    scoring.add_argument('--transactions', type=Path, required=True)
    scoring.add_argument('--history', type=Path)
    scoring.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == 'train':
            print(json.dumps(train(args.pack, args.output), indent=2))
        else:
            count = predict(args.model, args.transactions, args.output, args.history)
            print(f'Wrote {count} synthetic-pattern scores to {args.output}')
    except (ValueError, KeyError, OSError) as error:
        parser.exit(2, f'{error}\n')


if __name__ == '__main__':
    main()
