import { useState } from 'react';
import { Navigate, useLocation, useNavigate } from 'react-router-dom';

import { useAuth } from '../contexts/AuthContext';

export default function Login() {
  const { authenticated, loading, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [recoveryOpen, setRecoveryOpen] = useState(false);
  const requested = location.state?.from;
  const destination =
    typeof requested === 'string' &&
    requested.startsWith('/') &&
    !requested.startsWith('//') &&
    !requested.includes('\\') &&
    !/[\r\n]/.test(requested) &&
    !requested.startsWith('/login')
      ? requested
      : '/';

  if (!loading && authenticated) return <Navigate to={destination} replace />;

  async function submit(event) {
    event.preventDefault();
    if (submitting) return;
    setSubmitting(true);
    setError('');
    try {
      await login(email.trim(), password);
      navigate(destination, { replace: true });
    } catch (requestError) {
      setError(requestError.message || 'Sign in failed.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="login-shell">
      <section className="login-story" aria-label="P.A.T.H. product principle">
        <div className="login-brand">
          <span className="brand-mark" /> P.A.T.H.
        </div>
        <div>
          <p className="eyebrow">Public anomaly surveillance</p>
          <h1>Screen unusual fund activity without turning a score into an accusation.</h1>
          <p className="lead">
            P.A.T.H. prioritizes statistically unusual disbursals for authorized human review above
            the system of record.
          </p>
        </div>
        <div className="principle-card">
          <span className="principle-dot" /> Unusual ≠ Fraudulent
        </div>
      </section>
      <section className="login-panel">
        <div className="login-brand-heading">
          <span className="path-mark large">P</span>
          <span>P.A.T.H.</span>
        </div>
        <form className="login-form" onSubmit={submit} aria-busy={submitting}>
          <p className="eyebrow">Secure workspace</p>
          <h2>Sign in</h2>
          <p className="muted">Use an account provisioned by a P.A.T.H. administrator.</p>
          <label htmlFor="email">Email</label>
          <input
            id="email"
            type="email"
            autoComplete="username"
            required
            maxLength={254}
            disabled={submitting}
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
          <label htmlFor="password">Password</label>
          <input
            id="password"
            type={showPassword ? 'text' : 'password'}
            autoComplete="current-password"
            required
            minLength={8}
            maxLength={128}
            disabled={submitting}
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
          <button
            type="button"
            className="button subtle"
            aria-controls="password"
            aria-pressed={showPassword}
            onClick={() => setShowPassword((value) => !value)}
          >
            {showPassword ? 'Hide password' : 'Show password'}
          </button>
          {error ? (
            <div className="inline-error" role="alert" aria-live="assertive">
              {error}
            </div>
          ) : null}
          <button type="submit" className="button primary wide" disabled={submitting}>
            {submitting ? 'Signing in…' : 'Sign in'}
          </button>
          <button
            type="button"
            className="button ghost"
            aria-expanded={recoveryOpen}
            aria-controls="password-recovery"
            onClick={() => setRecoveryOpen((value) => !value)}
          >
            Forgot password?
          </button>
          {recoveryOpen && (
            <p id="password-recovery" className="muted" role="status">
              Contact your P.A.T.H. administrator to reset your password. A reset requires a
              password change at the next sign-in. This application does not send self-service
              recovery emails.
            </p>
          )}
        </form>
      </section>
    </main>
  );
}
