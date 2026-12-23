"""Offline checks for the author-protected article and current result tables."""
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'manuscript/mvp3'


def main():
    article = (DATA / 'index.qmd').read_text(encoding='utf-8')
    prefix = article.split('# Methodology\n', 1)[0]
    expected = '1af9f9d3460908b6cf870b332323bb0955b2869d7584c0eabf644b3a8e74b85d'
    scope = json.loads((DATA / 'editorial-scope.json').read_text(encoding='utf-8'))
    assert scope['protected_prefix_sha256'] == expected
    intro = article.split('# Related Work\n', 1)[0]
    assert hashlib.sha256(intro.encode()).hexdigest() == scope['protected_intro_prefix_sha256']
    assert hashlib.sha256(prefix.encode()).hexdigest() in {
        expected, scope['luthra_review_prefix_sha256'], scope['eth_addendum_prefix_sha256']
    }
    snapshot = json.loads((DATA / 'snapshot.json').read_text(encoding='utf-8'))
    with (DATA / 'medium-results.csv').open(encoding='utf-8', newline='') as f:
        medium = list(csv.DictReader(f))
    with (DATA / 'instances66.csv').open(encoding='utf-8', newline='') as f:
        instances = list(csv.DictReader(f))
    assert len(instances) == len({r['instance'] for r in instances}) == 66
    assert len(medium) == snapshot['medium_terminal_collections']
    assert sum(r['original_collector_accepted'] == 'True' for r in medium) == snapshot['accepted_medium_labels_original_collector']
    assert snapshot['primary_native_returns_received'] == 60 + 30 + len(medium)
    m9 = next(r for r in medium if r['instance'] == 'M9')
    assert m9['native_status'] == '9' and m9['final_audit'] == 'unqualified'
    assert m9['original_collector_accepted'] == 'False'
    assert abs(float(m9['final_gap_fraction']) - 0.10641970166353285) < 1e-15
    for r in instances:
        for target in ['0.1', '0.05', '0.01', '0.0001']:
            origin = r['target_' + target + '_origin']
            time = r['target_' + target + '_s']
            if origin == 'final_runtime_upper_bound':
                assert r['final_audit'] == 'qualified'
                assert time and float(time) == float(r['label_native_s'])
                assert float(r['final_gap_pct']) <= float(target) * 100
    assert snapshot['S4_results_received'] is False
    print('MVP3 editorial checks passed: PR97 sections, 66 parents, medium outcomes and timing provenance.')


if __name__ == '__main__':
    main()
