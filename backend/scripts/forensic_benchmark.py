"""Run the integrated API benchmark. Supply PATH_RESEARCH_EMAIL/PASSWORD privately."""

import argparse
import json
import os
import time
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rows', type=int, default=900)
    parser.add_argument('--trees', type=int, default=32)
    parser.add_argument('--grain', default='transactions')
    parser.add_argument('--evaluate', action='store_true')
    parser.add_argument('--base-url', default='http://127.0.0.1:18000')
    args = parser.parse_args()
    origin = urlsplit(args.base_url)
    if (
        origin.scheme not in ('http', 'https')
        or not origin.hostname
        or origin.username
        or origin.password
        or origin.path not in ('', '/')
        or origin.query
        or origin.fragment
    ):
        raise ValueError('Base URL must be an HTTP(S) origin without credentials or a path')
    args.base_url = args.base_url.rstrip('/')
    form = urlencode(
        {'username': os.environ['PATH_RESEARCH_EMAIL'], 'password': os.environ['PATH_RESEARCH_PASSWORD']}
    ).encode()
    login = Request(  # noqa: S310 -- validated HTTP(S) origin
        args.base_url + '/api/auth/login',
        data=form,
        headers={'Content-Type': 'application/x-www-form-urlencoded'},
    )
    with urlopen(login, timeout=30) as response:  # noqa: S310 -- explicit CLI-selected API origin
        token = json.load(response)['access_token']

    def call(path: str, body: dict | None = None) -> dict:
        request = Request(  # noqa: S310 -- validated HTTP(S) origin
            args.base_url + '/api/v1/forensics' + path,
            data=json.dumps(body).encode() if body is not None else None,
            headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'},
        )
        with urlopen(request, timeout=120) as result:  # noqa: S310 -- authenticated CLI-selected API
            return json.load(result)

    def wait(identity: str) -> dict:
        deadline = time.monotonic() + 1200
        while time.monotonic() < deadline:
            row = call('/jobs/' + identity)
            if row['status'] in ('completed', 'failed', 'cancelled'):
                if row['status'] != 'completed':
                    raise RuntimeError('Research job did not complete: ' + row['stage'])
                return row
            time.sleep(2)
        raise TimeoutError('Research job exceeded benchmark time limit; inspect persisted job status')

    body = {'entity_type': args.grain, 'max_rows': args.rows, 'n_estimators': args.trees}
    if args.grain != 'transactions':
        body['algorithms'] = ['if']
    start = time.perf_counter()
    job = wait(call('/jobs', body)['id'])
    models = [row for row in call('/models?limit=100')['items'] if row['id'] in job['model_ids']]
    evaluations = []
    inference = []
    for model in models:
        if args.evaluate:
            evaluations.append(call('/models/' + model['id'] + '/evaluate', {}))
        run = wait(call('/models/' + model['id'] + '/inference', {})['id'])
        inference.append(run['result'])
    result = {
        'job': job,
        'models': models,
        'evaluations': evaluations,
        'inference': inference,
        'wall_seconds': time.perf_counter() - start,
        'notice': (
            'Measured synthetic benchmark only; not full-dataset or fraud validation '
            'unless explicitly established.'
        ),
    }
    output = (
        Path(__file__).resolve().parents[2] / '.local' / f'level4-benchmark-{args.grain}-{args.rows}.json'
    )
    output.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(
        json.dumps(
            {
                'processed': job['processed'],
                'models': len(models),
                'new_alerts': sum(row['new_alerts'] for row in inference),
                'report': str(output),
            }
        )
    )


if __name__ == '__main__':
    main()
