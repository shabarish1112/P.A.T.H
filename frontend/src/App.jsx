import { Navigate, Route, Routes, useLocation } from 'react-router-dom';

import { AsyncState } from './components/AsyncState';
import { Layout } from './components/Layout';
import { useAuth } from './contexts/AuthContext';
import Admin from './pages/Admin';
import Analytics from './pages/Analytics';
import Anomalies from './pages/Anomalies';
import Control from './pages/Control';
import Dashboard from './pages/Dashboard';
import Datasets from './pages/Datasets';
import Investigation from './pages/Investigation';
import Login from './pages/Login';
import ChangePassword from './pages/ChangePassword';
import Queue from './pages/Queue';
import Profiles from './pages/Profiles';
import Transactions from './pages/Transactions';
import Government from './pages/Government';
import Governance from './pages/Governance';
import FinancialIntelligence from './pages/FinancialIntelligence';
import FinancialDocuments from './pages/FinancialDocuments';
import IntelligenceProfile from './pages/IntelligenceProfile';
import Forensics from './pages/Forensics';
import ResearchRecord from './pages/ResearchRecord';
import Investigations from './pages/Investigations';

function ProtectedRoute() {
  const auth = useAuth();
  const location = useLocation();
  if (auth.loading) return <AsyncState loading />;
  if (!auth.authenticated)
    return (
      <Navigate
        to="/login"
        replace
        state={{ from: location.pathname + location.search + location.hash }}
      />
    );
  if (auth.user?.must_change_password && location.pathname !== '/change-password') {
    return <Navigate to="/change-password" replace />;
  }
  return <Layout />;
}

function AdminRoute() {
  const auth = useAuth();
  if (auth.user?.role !== 'admin') return <Navigate to="/" replace />;
  return <Admin />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<ProtectedRoute />}>
        <Route index element={<Dashboard />} />
        <Route path="change-password" element={<ChangePassword />} />
        <Route path="investigations" element={<Investigations />} />
        <Route path="investigations/:identity" element={<Investigations />} />
        <Route path="datasets" element={<Datasets />} />
        {['contractors', 'agencies', 'departments', 'projects'].map((kind) => (
          <Route
            key={kind}
            path={`${kind}/:identity`}
            element={<IntelligenceProfile kind={kind} />}
          />
        ))}
        <Route path="government/:kind" element={<Government />} />
        <Route path="government/:kind/:identity" element={<Government />} />
        <Route path="intelligence/document-chain/:transactionId" element={<FinancialDocuments />} />
        <Route path="intelligence/:module" element={<FinancialIntelligence />} />
        <Route path="compliance" element={<Governance kind="cases" />} />
        <Route path="compliance/:identity" element={<Governance kind="cases" />} />
        <Route path="documents" element={<Governance kind="documents" />} />
        <Route path="documents/:identity" element={<Governance kind="documents" />} />
        <Route path="transactions" element={<Transactions />} />
        <Route path="profiles/:kind" element={<Profiles />} />
        <Route path="control" element={<Control />} />
        <Route path="forensics/research-record/:identity" element={<ResearchRecord />} />
        <Route path="forensics/:mode" element={<Forensics />} />
        <Route path="forensics/:mode/:identity" element={<Forensics />} />
        <Route path="anomalies" element={<Anomalies />} />
        <Route path="investigation" element={<Investigation />} />
        <Route path="investigation/:transactionId" element={<Investigation />} />
        <Route path="analytics" element={<Analytics />} />
        <Route path="queue" element={<Queue />} />
        <Route path="admin" element={<AdminRoute />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
