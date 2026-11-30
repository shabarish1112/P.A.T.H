"""Export aggregate documentation from immutable measured results, never fabricate metrics."""

import json
from pathlib import Path


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    local, docs = root / '.local', root / 'docs'
    result = json.loads((local / 'level4-1-locked-results.json').read_text(encoding='utf-8-sig'))
    report = result['report']
    diagnostic = json.loads((local / 'level4-1-zero-recall-audit.json').read_text(encoding='utf-8'))
    errors = json.loads((local / 'level4-1-failure-analysis.json').read_text(encoding='utf-8'))
    resources = json.loads((local / 'level4-1-resources.json').read_text(encoding='utf-8-sig'))
    manifest = json.loads((local / 'level4-1-benchmark-manifest.json').read_text(encoding='utf-8'))
    if report['status'] != 'evaluated_once':
        raise ValueError('A completed locked report is required')
    primary = report['primary_result']
    candidate = next(row for row in result['items'] if row['id'] == primary['candidate_id'])
    primary_errors = next(row for row in errors['models'] if row['candidate_id'] == primary['candidate_id'])
    marker = 'Generated from the locked Level 4.1 artifacts; original evaluations remain preserved.'

    def write(name: str, title: str, body: str) -> None:
        (docs / name).write_text(f'# {title}\n\n{marker}\n\n{body.strip()}\n', encoding='utf-8')

    def table(headers: list[str], rows: list[list]) -> str:
        return '\n'.join(
            [
                '| ' + ' | '.join(headers) + ' |',
                '| ' + ' | '.join(['---'] * len(headers)) + ' |',
                *['| ' + ' | '.join(str(value) for value in row) + ' |' for row in rows],
            ]
        )

    survival = diagnostic['survival']
    coverage = diagnostic['ground_truth']
    write(
        'GROUND_TRUTH_COVERAGE_REPORT.md',
        'Ground-truth coverage audit',
        f'Active operational dataset: {diagnostic["dataset_id"]}. {coverage["scenario_records"]} records / '
        f'{coverage["unique_positive_transactions"]} unique transaction '
        f'labels; {coverage["duplicates"]} duplicates; '
        f'{len(coverage["unresolved_references"])} unresolved references. '
        f'All labels describe unusual_processing_hour.\n\n'
        + table(
            ['Financial year', 'Positive transactions'],
            [[key, value] for key, value in sorted(coverage['financial_years'].items())],
        )
        + (
            '\n\nOnly transactions have independent positive labels. '
            'Related identifiers are affected context, not independently '
            'verified positive entities:\n\n'
        )
        + table(
            ['Related grain reference', 'Distinct affected IDs'],
            [[key, value] for key, value in coverage['affected_context_not_independent_labels'].items()],
        )
        + '\n\nProtected population by dataset version:\n\n'
        + table(
            ['Version', 'Scenario records'],
            [[row['_id'], row['scenarios']] for row in coverage['dataset_versions']],
        )
        + (
            '\n\nThe original source lacks independent scenario-group '
            'metadata and explicit negative labels. Unlabelled does not '
            'mean verified normal. Protected per-record truth stays in '
            'the evaluator and ignored audit artifacts.'
        ),
    )
    write(
        'LABEL_SURVIVAL_REPORT.md',
        'Original label survival accounting',
        table(
            ['Stage', 'Positive observations'],
            [[key, value] for key, value in survival.items() if isinstance(value, int)],
        )
        + '\n\n'
        + table(
            ['Partition', 'Rows', 'Positive', 'Explicit negative', 'Unlabelled'],
            [
                [
                    key,
                    value['observations'],
                    value['positives'],
                    value['explicit_negatives'],
                    value['unlabelled'],
                ]
                for key, value in survival['partitions'].items()
            ],
        )
        + (
            '\n\nAll 1000 labels align and survive settled-cash '
            'eligibility. Hash sampling retains six, with 994 outside the '
            'sample. Preprocessing imputes/drops columns but removes no '
            'sampled observations; no original evaluation label join was '
            'lost. The five-positive test set is now diagnostic only. The '
            'new cohort uses explicit construction labels and separate '
            'scenario groups.'
        ),
    )
    write(
        'RESEARCH_BENCHMARK_SPECIFICATION.md',
        'Sealed research benchmark v1',
        f'ID: {manifest["id"]}. Operational scope: '
        f'{manifest["dataset_id"]}. Records are separate from every '
        f'ecosystem source collection.\n\n'
        + table(
            ['Partition', 'Observations', 'Positive', 'Scenario/control groups'],
            [
                [key, value['observations'], value['positive'], value['groups']]
                for key, value in report['population'].items()
            ],
        )
        + f'\n\nConfiguration checksum: {manifest["configuration_checksum"]}. '
        f'Feature checksum: {manifest["feature_schema_checksum"]}. Record '
        f'checksum: {manifest["records_checksum"]}.\n\n'
        + (
            'The 8732 controlled records use 1000 pre-2017 financial '
            'context templates from the published national counterpart. '
            'The protected baseline has no recorded_at, so it was not '
            'backfilled or modified. New atomic synthetic '
            'payment/invoice/measurement/approval snapshots have explicit '
            'observation/availability dates. This is not a re-extraction '
            'of 8732 original payments.\n\n'
        )
        + (
            'Training occurs in calendar 2017, validation in 2022 and '
            'testing in 2025. Group IDs are opaque; related payment '
            'events remain within one partition. Final record IDs and '
            'checksums were sealed before experiments. Only '
            'training/validation labels were read during selection; final '
            'labels opened after candidate IDs and thresholds were '
            'frozen. The holdout is permanently consumed. Repeating '
            'tuning returns 409. Exact-configuration recovery from an '
            'infrastructure failure reuses checksummed candidate '
            'artifacts; it cannot change a frozen selection.\n\n'
        )
        + (
            'Controls are explicitly constructed consistent observations, '
            'including documented emergency approvals, high-value valid '
            'payments and duplicate precursors. They are not claims of '
            'real-world normality. Positive prevalence is deliberately '
            'enriched for research; it is not national operational '
            'prevalence.'
        ),
    )
    scenario_rows = [
        [
            'historical_amount',
            'vendor mean/median/MAD, amount',
            'Four amount factors; local-history difficulty',
        ],
        ['duplicate_settlement', 'prior payment reference, invoice source', 'Related precursor/payment pair'],
        ['allocation_mismatch', 'allocation_error', 'Four mismatch magnitudes'],
        [
            'excess_payable',
            'invoice_ratio and invoice_net_error',
            'Four ratios; may co-occur with arithmetic inconsistency',
        ],
        ['invoice_net_inconsistency', 'invoice_net_error', 'Four deduction adjustment magnitudes'],
        ['unlinked_reversal', 'unlinked_reversal', 'Binary missing-original-reference condition'],
        [
            'payment_frequency',
            'rolling counts and previous interval',
            'Four-payment related burst; severity levels not independently established',
        ],
        ['excess_certified', 'certified_ratio', 'Four ratio magnitudes'],
        [
            'outside_approved_hours',
            'cyclic hour and outside_approved_hours',
            'Binary approval-hours inconsistency; approved night controls remain negative',
        ],
    ]
    write(
        'ANOMALY_SCENARIO_CATALOG.md',
        'Scenario observability and limitations',
        table(
            ['Supported category', 'Observable evidence/features', 'Construction/difficulty'], scenario_rows
        )
        + (
            '\n\nNo scenario/category/group identifier enters a '
            'predictive matrix. Magnitude factors are 1.1, 1.5, 3 and 8 '
            'where applicable; binary cases and fixed-size bursts do not '
            'claim four distinct severity levels. Controlled conditions '
            'are review observations, not fraud. Legitimate approved '
            'changes and shared ownership are not labelled inherently '
            'anomalous.\n\n'
        )
        + (
            'The remaining proposed procurement eligibility, bid '
            'distributions, capacity, credential validity, retention, '
            'approved contract variations, independent physical progress, '
            'ownership/network concentration and shared-account scenarios '
            'are not constructed in this cohort. Their necessary records '
            'or validated feature definitions are absent; no fake labels '
            'or placeholder detection claims are made. '
            'Graph/peer/seasonal ablations remain unavailable.'
        ),
    )
    quality = report['feature_quality']['train']
    write(
        'FEATURE_QUALITY_REPORT.md',
        'Measured feature quality',
        table(
            [
                'Feature',
                'Rows',
                'Missing fraction',
                'Min',
                'Median',
                'Max',
                'Variance',
                'Cardinality',
                'Constant',
            ],
            [
                [
                    key,
                    value['observations'],
                    round(value['missing_fraction'], 4),
                    value['minimum'],
                    value['quantiles'][2] if value['quantiles'] else 'unavailable',
                    value['maximum'],
                    value['variance'],
                    value['cardinality'],
                    value['constant'],
                ]
                for key, value in quality['features'].items()
            ],
        )
        + '\n\nTraining high-correlation pairs:\n\n'
        + table(
            ['First', 'Second', 'Correlation'],
            [
                [row['first'], row['second'], round(row['correlation'], 5)]
                for row in quality['high_correlations']
            ],
        )
        + (
            '\n\nFull per-partition distributions, quantiles, invalid '
            'counts and constants are in the protected locked report. '
            'Training medians/scales alone fit preprocessing. Same-day '
            'and future source information are excluded. Missingness '
            'stays explicit. No scenario IDs, split IDs, raw party '
            'identifiers or construction flags enter the allowlist. No '
            'test-guided feature pruning was performed.'
        ),
    )
    ablations = [row for row in result['items'] if row['seed'] == 42 and row['algorithm'] == 'if']
    write(
        'FEATURE_ABLATION_REPORT.md',
        'Validation-only feature ablation',
        table(
            ['Group', 'Trees', 'Validation precision', 'Recall', 'F1', 'AP', 'Threshold'],
            [
                [
                    row['feature_group'],
                    row['configuration']['n_estimators'],
                    *[
                        round(row['validation'][key], 5)
                        for key in ('precision', 'recall', 'f1', 'average_precision', 'threshold')
                    ],
                ]
                for row in ablations
            ],
        )
        + (
            '\n\nBasic timing/amount, financial ratios, historical '
            'behavior, reference/approval context and combined features '
            'were compared on validation only. Combined has two '
            'hyperparameter variants; these are not a perfectly '
            'single-factor ablation. No separate project/graph feature '
            'group is claimed. The final holdout never selected feature '
            'groups.'
        ),
    )
    write(
        'HYPERPARAMETER_EXPERIMENTS.md',
        'Actual bounded hyperparameter experiments',
        table(
            [
                'Algorithm',
                'Group',
                'Seed',
                'Trees',
                'Samples',
                'Feature fraction',
                'Validation F1',
                'Training seconds',
                'Artifact bytes',
            ],
            [
                [
                    row['algorithm'],
                    row['feature_group'],
                    row['seed'],
                    row['configuration']['n_estimators'],
                    row['configuration']['max_samples'],
                    row['configuration']['max_features'],
                    round(row['validation']['f1'], 5),
                    round(row['training_seconds'], 4),
                    row['artifact_bytes'],
                ]
                for row in result['items']
            ],
        )
        + (
            '\n\n25 candidates were retained, including unsuccessful '
            'configurations. IF uses 100/200 trees, EIF 32/64 and DIF '
            '32/64 total-tree budgets. Larger DIF uses six 20-dimensional '
            'representations and width 64; smaller DIF uses four '
            '12-dimensional representations and width 32. CPU execution '
            'is bounded. Seeds 42/77/113 vary randomized algorithms; the '
            'statistical baseline is deterministic, so its three repeats '
            'are not independent randomized experiments. This is a '
            'prespecified small staged search, not exhaustive '
            'optimization or all suggested tree sizes.\n\n'
        )
        + (
            'Configurations, validation scores, checksummed JSON '
            'artifacts, split fingerprints and measured timings are '
            'immutable. Initial live candidates predate additional '
            'per-candidate environment fields; installed environment is '
            'verified separately, not retroactively invented. In-memory '
            'candidate cache recovery does not replace original outcomes.'
        ),
    )
    val = candidate['validation']
    write(
        'THRESHOLD_OPTIMIZATION_REPORT.md',
        'Validation threshold selection and capacity',
        f'Selected primary: {primary["algorithm"]} / {primary["feature_group"]} / seed {primary["seed"]}. '
        f'Frozen normalized threshold: {val["threshold"]:.12f}; operator is strictly greater-than. '
        f'Validation precision {val["precision"]:.6f}, recall '
        f'{val["recall"]:.6f}, F1 {val["f1"]:.6f}, alerts '
        f'{val["alerts"]}.\n\n'
        + (
            'Four validation objectives are implemented: balanced F1, '
            'high recall with at most 250 alerts/thousand, high precision '
            'and review-capacity constraints. The executed principal '
            'protocol used balanced F1. The administrator simulator '
            'recomputes actual stored validation scores at a requested '
            'threshold/capacity, including confusion counts and estimated '
            'review days. It never interpolates test performance. New '
            'thresholds cannot overwrite a qualified model after locked '
            'final evaluation; a new benchmark/model version is '
            'required.\n\n'
        )
        + (
            'Threshold ties and constant distributions use explicit '
            'strict comparisons. NaN, infinity, empty score arrays and '
            'misaligned labels are rejected. No final-test threshold was '
            'tuned.'
        ),
    )
    headers = [
        'Model',
        'Seed',
        'Group',
        'Train/val/test',
        'Test positive',
        'Threshold',
        'TP',
        'FP',
        'TN',
        'FN',
        'P',
        'R',
        'F1',
        'AP',
        'PR-AUC',
        'ROC-AUC',
        'FPR',
        'P@50',
        'Train seconds',
        'Score seconds',
        'Isolated peak memory',
    ]
    rows = []
    for model in report['final_models']:
        m = model['metrics']
        rows.append(
            [
                model['algorithm'],
                model['seed'],
                model['feature_group'],
                '2828/2292/3612',
                m['positives'],
                round(m['threshold'], 6),
                *[m[key] for key in ('true_positive', 'false_positive', 'true_negative', 'false_negative')],
                *[
                    round(m[key], 5)
                    for key in (
                        'precision',
                        'recall',
                        'f1',
                        'average_precision',
                        'pr_auc',
                        'roc_auc',
                        'false_positive_rate',
                        'precision_at_50',
                    )
                ],
                round(
                    next(row for row in result['items'] if row['id'] == model['candidate_id'])[
                        'training_seconds'
                    ],
                    4,
                ),
                round(model['inference_seconds'], 4),
                'not measured',
            ]
        )
    comparison = (
        '## Level 4.1: separate locked controlled cohort\n\n' + marker + '\n\n' + table(headers, rows)
    )
    comparison += (
        '\n\nThis is a different benchmark, not an apples-to-apples '
        'improvement over the preserved original zero-recall table. '
        'Primary selection used validation; the slightly higher '
        'held-out F1 of another seed did not replace it. AP is '
        'average precision; PR-AUC is trapezoidal area over the '
        'actual precision-recall curve. No ordinary accuracy headline '
        'is used. Per-model isolated peak memory was not measured.\n'
    )
    path = docs / 'MODEL_COMPARISON_REPORT.md'
    original = (
        path.read_text(encoding='utf-8').split('## Level 4.1: separate locked controlled cohort')[0].rstrip()
    )
    path.write_text(original + '\n\n' + comparison, encoding='utf-8')
    write(
        'HYBRID_DETECTION_EVALUATION.md',
        'Rule, ensemble and hybrid results',
        table(
            ['Detection source', 'Precision', 'Recall', 'F1', 'FPR'],
            [
                [
                    key,
                    *[
                        round(report[key][metric], 6)
                        for metric in ('precision', 'recall', 'f1', 'false_positive_rate')
                    ],
                ]
                for key in ('deterministic_rules', 'equal_weight_ensemble', 'hybrid_rules_plus_ml')
            ],
        )
        + (
            '\n\nRules inspect supplied arithmetic, allocations, '
            'certified amounts, reference reuse and approved hours. They '
            'are deterministic validations, not ML predictions. '
            'Equal-weight normalized ranks are fixed across aligned '
            'selected models. The hybrid uses rule OR ensemble evidence; '
            'it adds false positives and does not outperform rules here. '
            'No superiority is assumed. Validation-selected arbitrary '
            'weights and separate graph-enhanced ensembles were not '
            'executed or retrofitted after seeing test results.'
        ),
    )
    for name, key, title in [
        ('FALSE_POSITIVE_ANALYSIS.md', 'false_positive', 'False-positive analysis'),
        ('FALSE_NEGATIVE_ANALYSIS.md', 'false_negative', 'False-negative analysis'),
    ]:
        counts = primary_errors['categories'][key]
        body = table(
            ['Primary candidate error category', 'Observations'],
            [[category, count] for category, count in counts.items()],
        )
        body += (
            '\n\nPrimary candidate is the frozen validation-selected '
            'statistical baseline. Full category counts use all held-out '
            'observations, not only the 25 UI examples. Per-record '
            'labels/IDs remain in restricted artifacts and administrator '
            'evidence pages. No difficult examples were deleted.\n\n'
        )
        body += (
            (
                '109 of 300 documented unusual controls were flagged versus '
                '30 ordinary constructed controls. High value and valid '
                'night-time approvals can remain rare numerical observations '
                'despite valid authorization. Models must distinguish rarity '
                'from inconsistency; do not relabel these controls positive.'
            )
            if key == 'false_positive'
            else (
                'All 96 frequency-scenario observations were missed. Other '
                'misses include subtle historical amounts and mild '
                'ratio/arithmetic deviations. Raw global count windows lack '
                'sufficient cohort/seasonal opportunity normalization. '
                'Inference about causes remains a hypothesis supported by '
                'these measured errors, not causal attribution. Do not lower '
                'thresholds on this test set.'
            )
        )
        write(name, title, body)
    write(
        'FULL_DATASET_TRAINING_REPORT.md',
        'Actual population and resource scope',
        (
            'Operational eligible population: 200000 transactions; all '
            '1000 original positive labels survived source/eligibility '
            'checks. No full 200000-row training claim is made. The '
            'separate constructed cohort has 8732 records and all 8732 '
            'historical feature rows were processed. Training used 2828, '
            'validation 2292 and test 3612 distinct observations. Final '
            'scoring repeats the same 3612 rows across 12 frozen '
            'model/seed choices; it is not 43344 independent '
            'observations.\n\n'
        )
        + f'Current resource evidence: {resources["total_physical_kib"]} KiB '
        f'physical RAM total, {resources["free_physical_kib"]} KiB free. ' + f'API process peak working set '
        f'{resources["api_peak_working_set_bytes"]} bytes since startup, '
        f'including diagnostics and experiments; not isolated detector '
        f'memory.\n\n'
        + (
            'Full national extraction/training remains deferred with '
            'approximately 0.8 GiB free physical RAM. Original extractor '
            'retains many Python snapshot objects and is not certified '
            'for that memory budget. New research persistence supports '
            'resumable 500-row batches; the first live run preceded that '
            'optimization and its timings include individual writes. '
            'Exact-config resume and sealed-holdout protection are '
            'regression-tested. No GPU or production throughput claim is '
            'made.'
        ),
    )
    write(
        'GENERALIZATION_EVALUATION.md',
        'Measured uncertainty and generalization limits',
        table(
            ['Algorithm', 'Seed', 'Group-bootstrap recall interval', 'Contractor-cluster recall interval'],
            [
                [
                    row['algorithm'],
                    row['seed'],
                    row['metrics']['group_bootstrap_recall_interval'],
                    next(item for item in errors['models'] if item['candidate_id'] == row['candidate_id'])[
                        'contractor_cluster_recall_interval'
                    ],
                ]
                for row in report['final_models']
            ],
        )
        + (
            '\n\n200 fixed-seed cluster bootstrap samples quantify '
            'uncertainty; groups include correlated precursor/burst '
            'events. Contractor-cluster intervals provide an additional '
            'dependence sensitivity analysis, not proof of population '
            'coverage. Wilson intervals are also reported but do not '
            'account for clustering.\n\n'
        )
        + (
            'The test cohort has zero previously unseen contractor '
            'observations and zero unseen agency observations; those '
            'evaluations are not estimable. Distinct scenario groups do '
            'not equal unseen scenario templates. No independent '
            'construction-seed, geography, template, inflation or '
            'seasonal generalization experiment is claimed. Model-seed '
            'variation alone is not data-generation generalization.'
        ),
    )
    m = primary['metrics']
    write(
        'LEVEL_4_1_COMPLETION_REPORT.md',
        'Level 4.1 acceptance decision',
        (
            '**Decision C: research quality remains insufficient, with '
            'documented root causes and next corrective '
            'experiments.**\n\n'
        )
        + f'The preserved diagnostic confirms sampling loss (994 labels) and '
        f'absent processing-hour evidence. A separate 8732-record, '
        f'nine-category benchmark now provides 288 held-out positives in '
        f'216 positive scenario groups. The 25-candidate validation-only '
        f'search selected {primary["algorithm"]} / seed {primary["seed"]} '
        f'at threshold {m["threshold"]:.12f}. Test TP/FP/TN/FN = '
        f'{m["true_positive"]}/{m["false_positive"]}/'
        f'{m["true_negative"]}/{m["false_negative"]}; '
        f'precision {m["precision"]:.6f}, recall {m["recall"]:.6f}, '
        f'F1 {m["f1"]:.6f}, AP {m["average_precision"]:.6f}. '
        'No qualifying model was registered or activated.\n\n'
        + table(
            ['Gate', 'Passed'], [[key, value] for key, value in primary['promotion_gate']['checks'].items()]
        )
        + (
            '\n\nImplemented: protected coverage/survival diagnostics, '
            'strict score validation, sealed group-isolated cohort, '
            'historically valid observable features, measured '
            'hyperparameter/ablation/seed comparisons, validation '
            'capacity simulator, immutable final report, '
            'uncertainty/failure analysis, artifact integrity and '
            'fail-closed activation gates. Original source/baseline/model '
            'results are preserved.\n\n'
        )
        + (
            'Outstanding: meaningful detection quality across categories; '
            'opportunity/peer/seasonal-normalized frequency features; '
            'richer documented legitimate controls; independent '
            'generation-seed/template/unseen-entity holdouts; additional '
            'source-supported procurement/project/graph categories; '
            'validation-selected weighted ensembles; full national '
            'execution under an adequate bounded-memory design. No Level '
            '5, production or real-world fraud-quality claim is made.\n\n'
        )
        + (
            'Next protocol must be preregistered as a new version before '
            'opening its new final holdout. Compare local frequency '
            'distributions and rule/context-aware statistical models '
            'using validation only, retain the difficult controls, and '
            'require both quality and uncertainty/coverage gates. Do not '
            'regenerate v1 for favorable results.\n\nVerification '
            'evidence is finalized in BROWSER_VERIFICATION_REPORT.md and '
            'the continuation checkpoint; do not infer unperformed '
            'browser workflows from unit-test counts.'
        ),
    )
    print('Exported aggregate Level 4.1 reports; preserved original model comparison table.')


if __name__ == '__main__':
    main()
