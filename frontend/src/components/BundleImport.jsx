import { useState } from 'react';
import { Link } from 'react-router-dom';
import { apiRequest } from '../services/api';

const roles = {
  'transactions.csv': 'Payments to analyze and score',
  'vendors.csv': 'Vendor master records, linked by vendor ID',
  'agencies.csv': 'Agency master records, linked by agency ID',
  'transaction_labels.csv': 'Synthetic outcomes used for training and evaluation',
  'vendor_labels.csv': 'Validated vendor totals; excluded from prediction features',
  'agency_labels.csv': 'Validated agency totals; excluded from prediction features',
  'temporal_splits.csv': 'Chronological train, validation and test assignment',
};

export default function BundleImport({ onComplete }) {
  const [files, setFiles] = useState([]);
  const [replace, setReplace] = useState(false);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const zip = files.length === 1 && files[0].name.toLowerCase().endsWith('.zip');
  const valid =
    zip ||
    (files.length === 7 &&
      new Set(files.map((file) => file.name)).size === 7 &&
      files.every((file) => roles[file.name]));
  async function submit(event) {
    event.preventDefault();
    if (!valid || busy) return;
    setBusy(true);
    setError('');
    setResult(null);
    try {
      const body = new FormData();
      files.forEach((file) => body.append('files', file));
      const response = await apiRequest(`/api/datasets/bundle?confirm_replace=${replace}`, {
        method: 'POST',
        body,
        timeoutMs: 180000,
      });
      setResult(response);
      onComplete();
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="panel">
      <h2>Import complete training pack</h2>
      <p>
        Upload the synthetic ZIP or select all seven CSVs together. P.A.T.H. validates the links,
        trains from the labels, and scores every payment.
      </p>
      <form className="upload-form" onSubmit={submit}>
        <label>
          Training pack files
          <input
            type="file"
            multiple
            accept=".zip,.csv"
            disabled={busy}
            onChange={(event) => {
              setFiles(Array.from(event.target.files || []));
              setError('');
              setResult(null);
            }}
          />
        </label>
        {files.length > 0 && (
          <p>
            {zip
              ? 'ZIP selected: the server will validate all seven required files.'
              : `${files.length} of 7 CSV files selected.`}
          </p>
        )}
        <details open={files.length > 0}>
          <summary>File assignments</summary>
          <ul>
            {Object.entries(roles).map(([name, role]) => (
              <li key={name}>
                <strong>{name}</strong>: {role}{' '}
                {files.some((file) => file.name === name) ? '— Selected' : ''}
              </li>
            ))}
          </ul>
        </details>
        {files.length > 0 && !valid && (
          <p role="alert">Select one ZIP or all seven CSV files with their original filenames.</p>
        )}
        <label className="checkbox">
          <input
            type="checkbox"
            checked={replace}
            disabled={busy}
            onChange={(event) => setReplace(event.target.checked)}
          />{' '}
          Confirm replacement of the current active dataset
        </label>
        <button className="button primary" type="submit" disabled={!valid || busy}>
          {busy ? 'Validating, training and scoring…' : 'Import, train and score'}
        </button>
        {busy && (
          <p role="status">
            Please keep this page open. Your current dataset stays active until the complete import
            succeeds.
          </p>
        )}
        {error && (
          <p role="alert">
            {error} Refresh the dataset history before retrying if the request timed out.
          </p>
        )}
      </form>
      {result && (
        <div role="status">
          <p>
            <strong>Import complete:</strong> {result.transactions.toLocaleString()} payments,{' '}
            {result.vendors.toLocaleString()} vendors, {result.agencies.toLocaleString()} agencies.
          </p>
          <p>
            {result.review_recommended.toLocaleString()} payments recommended for review.{' '}
            {result.notice}
          </p>
          <p>{result.scope}</p>
          <Link className="record-link" to="/control">
            View held-out evaluation
          </Link>
          {' · '}
          <Link className="record-link" to="/profiles/vendors">
            View vendor profiles
          </Link>
          {' · '}
          <Link className="record-link" to="/profiles/agencies">
            View agency profiles
          </Link>
        </div>
      )}
    </section>
  );
}
