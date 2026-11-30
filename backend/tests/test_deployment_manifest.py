import tomllib
from pathlib import Path

import pytest

from .conftest import create_user, login


def test_vercel_manifest_includes_pinned_runtime_dependencies():
    backend = Path(__file__).resolve().parents[1]
    manifest = tomllib.loads((backend / 'pyproject.toml').read_text(encoding='utf-8'))
    runtime_requirements = {
        line.strip()
        for line in (backend / 'requirements.in').read_text(encoding='utf-8').splitlines()
        if line.strip() and not line.lstrip().startswith('#')
    }
    assert set(manifest['project']['dependencies']) == runtime_requirements
    assert any(item.startswith('fastapi==') for item in runtime_requirements)
    assert manifest['tool']['vercel']['entrypoint'] == 'app.main:app'


@pytest.mark.parametrize('route', ['forensics/jobs', 'research/experiments', 'investigations/national-jobs'])
def test_serverless_rejects_persistent_jobs_before_writing(client, db, monkeypatch, route):
    create_user(db, 'worker-check@example.com', 'admin')
    _, headers = login(client, 'worker-check@example.com')
    monkeypatch.setenv('VERCEL', '1')
    response = client.post('/api/v1/' + route, headers=headers, json={})
    assert response.status_code == 409
    assert 'persistent worker' in response.json()['error']['message']
    assert db.forensic_jobs.count_documents({}) == 0
    assert db.financial_detection_jobs.count_documents({}) == 0
