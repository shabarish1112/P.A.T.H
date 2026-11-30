import { memo } from 'react';
import { NavLink, useLocation } from 'react-router-dom';

import { NAV_ITEMS } from '../constants';
import { Icon } from './Icon';
import { useAuth } from '../contexts/AuthContext';

export const Sidebar = memo(function Sidebar({ mobileOpen, onMobileClose }) {
  const { user } = useAuth();
  const { pathname, search } = useLocation();
  const shared = new URLSearchParams(
    pathname.startsWith('/intelligence/') ||
    pathname === '/transactions' ||
    pathname.startsWith('/contractors/')
      ? search
      : '',
  );
  shared.delete('after');
  const collapsed = !mobileOpen;
  const visible = NAV_ITEMS.filter((item) => !item.admin || user?.role === 'admin');
  return (
    <>
      <aside
        className={`sidebar ${collapsed ? 'collapsed' : ''} ${mobileOpen ? 'mobile-open' : ''}`}
        aria-label="Primary navigation"
        role={mobileOpen ? 'dialog' : undefined}
        aria-modal={mobileOpen ? true : undefined}
      >
        {mobileOpen ? (
          <div className="brand-row">
            <button
              type="button"
              className="icon-button sidebar-close"
              aria-label="Close sidebar"
              title="Close sidebar"
              onClick={onMobileClose}
            >
              ×
            </button>
          </div>
        ) : null}
        <nav aria-label="Page navigation">
          {[
            ['Workspace', ['/', '/analytics', '/intelligence/expenditure']],
            [
              'Review',
              ['/anomalies', '/investigation', '/investigations', '/queue', '/compliance'],
            ],
            [
              'Data & models',
              [
                '/datasets',
                '/transactions',
                '/profiles/vendors',
                '/government/contractors',
                '/documents',
                '/control',
              ],
            ],
            ['Administration', ['/admin']],
          ].map(([group, paths]) => {
            const items = paths
              .map((path) => visible.find((item) => item.to === path))
              .filter(Boolean);
            return items.length ? (
              <div className="nav-group" key={group} role="group" aria-label={group}>
                {!collapsed && <span className="nav-group-label">{group}</span>}
                {items.map((item) => (
                  <NavLink
                    key={item.to}
                    to={
                      shared.size &&
                      ['/', '/transactions', '/intelligence/expenditure'].includes(item.to)
                        ? `${item.to}?${shared}`
                        : item.to
                    }
                    end={item.to === '/'}
                    aria-label={item.label}
                    title={collapsed ? item.label : undefined}
                    onClick={onMobileClose}
                    className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}
                  >
                    <span className="nav-icon" aria-hidden="true">
                      <Icon name={item.icon} />
                    </span>
                    {!collapsed ? <span>{item.label}</span> : null}
                  </NavLink>
                ))}
              </div>
            ) : null;
          })}
        </nav>
      </aside>
    </>
  );
});
