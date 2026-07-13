import React, { useState, useEffect } from 'react';
import { HashRouter, Routes, Route, Link, useLocation } from 'react-router-dom';
import { QueryClient, QueryClientProvider, useQuery } from '@tanstack/react-query';
import { 
  LayoutDashboard, 
  Briefcase, 
  FileText, 
  ClipboardList, 
  Settings as SettingsIcon, 
  Moon, 
  Sun,
  Activity
} from 'lucide-react';

const queryClient = new QueryClient();
const API_BASE = "http://127.0.0.1:8000/api/v1";

// --- MOCK PAGES ---
function Dashboard() {
  const { data: stats } = useQuery({
    queryKey: ['stats'],
    queryFn: async () => {
      const jobs = await fetch(`${API_BASE}/jobs`).then(r => r.json());
      const apps = await fetch(`${API_BASE}/applications`).then(r => r.json());
      return { jobs: jobs.length, apps: apps.length };
    },
    initialData: { jobs: 0, apps: 0 }
  });

  const { data: logs } = useQuery({
    queryKey: ['logs'],
    queryFn: () => fetch(`${API_BASE}/audit-logs`).then(r => r.json()),
    initialData: []
  });

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h2 className="text-2xl font-bold text-white">Dashboard Overview</h2>
          <p className="text-gray-400 text-sm">System infrastructure and quick stats.</p>
        </div>
      </div>
      
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="glass-panel p-6 rounded-xl flex items-center justify-between">
          <div>
            <span className="text-sm text-gray-400">Total Jobs Discovered</span>
            <h3 className="text-3xl font-bold mt-1 text-white">{stats.jobs}</h3>
          </div>
          <div className="p-3 bg-blue-500/10 text-blue-400 rounded-lg">
            <Briefcase size={24} />
          </div>
        </div>

        <div className="glass-panel p-6 rounded-xl flex items-center justify-between">
          <div>
            <span className="text-sm text-gray-400">Applications Created</span>
            <h3 className="text-3xl font-bold mt-1 text-white">{stats.apps}</h3>
          </div>
          <div className="p-3 bg-purple-500/10 text-purple-400 rounded-lg">
            <ClipboardList size={24} />
          </div>
        </div>
      </div>

      <div className="glass-panel p-6 rounded-xl">
        <h3 className="text-lg font-semibold mb-4 flex items-center gap-2 text-white">
          <Activity className="text-indigo-400" size={20} />
          System Audit Logs
        </h3>
        <div className="divide-y divide-white/5">
          {logs.map((log) => (
            <div key={log.id} className="py-3 flex justify-between items-start text-sm">
              <div>
                <span className="font-semibold text-gray-300">{log.action}</span>
                <p className="text-xs text-gray-500 mt-0.5">{log.details}</p>
              </div>
              <span className="text-xs text-gray-500">{new Date(log.timestamp).toLocaleTimeString()}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

function Jobs() {
  const { data: jobs } = useQuery({
    queryKey: ['jobs'],
    queryFn: () => fetch(`${API_BASE}/jobs`).then(r => r.json()),
    initialData: []
  });

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h2 className="text-2xl font-bold text-white">Discovered Jobs</h2>
          <p className="text-sm text-gray-400">Ingested postings from search agents.</p>
        </div>
      </div>

      <div className="glass-panel rounded-xl overflow-hidden">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-white/5 bg-white/2 text-gray-400">
              <th className="p-4">Job Title</th>
              <th className="p-4">Location</th>
              <th className="p-4">Source ID</th>
              <th className="p-4">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-white/5">
            {jobs.map((job) => (
              <tr key={job.id} className="hover:bg-white/1 transition-colors">
                <td className="p-4 font-semibold text-gray-200">{job.title}</td>
                <td className="p-4 text-gray-400">{job.location || 'Remote'}</td>
                <td className="p-4 text-gray-400">{job.id}</td>
                <td className="p-4">
                  <span className="text-xs bg-blue-500/10 text-blue-400 border border-blue-500/20 px-2 py-0.5 rounded-full capitalize">
                    {job.status}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function Applications() {
  const { data: apps } = useQuery({
    queryKey: ['applications'],
    queryFn: () => fetch(`${API_BASE}/applications`).then(r => r.json()),
    initialData: []
  });

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-white">Active Applications</h2>
        <p className="text-sm text-gray-400">Track and review submitted pipelines.</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {apps.map((app) => (
          <div key={app.id} className="glass-panel p-6 rounded-xl space-y-4">
            <div className="flex justify-between items-start">
              <div>
                <h3 className="font-semibold text-gray-200">{app.job?.title || 'Software Engineer'}</h3>
                <p className="text-xs text-gray-500">Google</p>
              </div>
              <span className="text-xs bg-purple-500/10 text-purple-400 border border-purple-500/20 px-2 py-0.5 rounded uppercase font-semibold">
                {app.status}
              </span>
            </div>
            <div className="text-xs text-gray-400 flex justify-between border-t border-white/5 pt-3">
              <span>Resume Used:</span>
              <span className="text-gray-300">{app.resume?.title || 'Main Tech Resume'}</span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function Resume() {
  const { data: resumes } = useQuery({
    queryKey: ['resumes'],
    queryFn: () => fetch(`${API_BASE}/resumes`).then(r => r.json()),
    initialData: []
  });

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-white">Resumes</h2>
        <p className="text-sm text-gray-400">Upload and configure default profile data.</p>
      </div>

      {resumes.map((res) => (
        <div key={res.id} className="glass-panel p-6 rounded-xl flex items-center justify-between">
          <div className="flex items-center gap-4">
            <div className="w-10 h-10 bg-blue-500/10 border border-blue-500/20 text-blue-400 rounded-lg flex items-center justify-center font-bold text-sm">
              {res.file_type.toUpperCase()}
            </div>
            <div>
              <span className="font-semibold text-gray-200 block">{res.title}</span>
              <span className="text-xs text-gray-500">{res.file_path || 'No file uploaded'}</span>
            </div>
          </div>
          {res.is_default && (
            <span className="text-[10px] bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 px-2 py-0.5 rounded font-semibold uppercase">
              Active Default
            </span>
          )}
        </div>
      ))}
    </div>
  );
}

function Settings() {
  const { data: settingsList } = useQuery({
    queryKey: ['settings'],
    queryFn: () => fetch(`${API_BASE}/settings`).then(r => r.json()),
    initialData: []
  });

  return (
    <div className="space-y-6 max-w-2xl">
      <div>
        <h2 className="text-2xl font-bold text-white">System Settings</h2>
        <p className="text-sm text-gray-400">Environment and configuration parameters.</p>
      </div>

      <div className="glass-panel p-6 rounded-xl space-y-4">
        {settingsList.map((setting) => (
          <div key={setting.id} className="flex flex-col gap-1.5">
            <label className="text-xs text-gray-400 uppercase font-semibold">{setting.key}</label>
            <input 
              type="text" 
              value={setting.value} 
              readOnly 
              className="glass-input px-4 py-2 rounded-lg text-sm"
            />
          </div>
        ))}
      </div>
    </div>
  );
}

function Layout() {
  const location = useLocation();
  const [darkMode, setDarkMode] = useState(true);

  useEffect(() => {
    document.documentElement.classList.toggle('dark', darkMode);
  }, [darkMode]);

  const navItems = [
    { path: '/', label: 'Dashboard', icon: LayoutDashboard },
    { path: '/jobs', label: 'Jobs', icon: Briefcase },
    { path: '/applications', label: 'Applications', icon: ClipboardList },
    { path: '/resumes', label: 'Resume', icon: FileText },
    { path: '/settings', label: 'Settings', icon: SettingsIcon },
  ];

  return (
    <div className="flex h-screen overflow-hidden">
      {/* Sidebar */}
      <aside className="w-64 glass-panel border-r border-white/5 flex flex-col justify-between shrink-0">
        <div>
          <div className="p-6 border-b border-white/5 flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-tr from-blue-500 to-indigo-600 flex items-center justify-center font-bold text-lg text-white">
              C
            </div>
            <div>
              <h1 className="font-bold text-lg leading-tight bg-gradient-to-r from-white to-blue-400 bg-clip-text text-transparent">
                CareerOS
              </h1>
              <span className="text-xs text-blue-400/80 font-medium">Phase 1 Infra</span>
            </div>
          </div>

          <nav className="p-4 space-y-1">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = location.pathname === item.path;
              return (
                <Link
                  key={item.path}
                  to={item.path}
                  className={`flex items-center gap-3 px-4 py-3 rounded-lg font-medium text-sm transition-all ${
                    active 
                      ? 'bg-blue-600/10 border-l-2 border-blue-500 text-blue-400'
                      : 'text-gray-400 hover:bg-white/5 hover:text-gray-200'
                  }`}
                >
                  <Icon size={18} />
                  {item.label}
                </Link>
              );
            })}
          </nav>
        </div>

        {/* Theme Selector Bottom */}
        <div className="p-4 border-t border-white/5 flex justify-between items-center text-sm text-gray-400">
          <span>Dark Mode</span>
          <button 
            onClick={() => setDarkMode(!darkMode)}
            className="p-1.5 rounded-lg border border-white/10 hover:bg-white/5 text-gray-300 cursor-pointer"
          >
            {darkMode ? <Moon size={16} /> : <Sun size={16} />}
          </button>
        </div>
      </aside>

      {/* Main container */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 border-b border-white/5 flex items-center justify-between px-8 bg-black/10 shrink-0">
          <span className="text-xs text-emerald-400 bg-emerald-950/40 border border-emerald-500/20 px-2 py-0.5 rounded-full flex items-center gap-1.5">
            <span className="w-1.5 h-1.5 bg-emerald-400 rounded-full animate-pulse"></span>
            Health: OK
          </span>
        </header>

        <div className="flex-1 overflow-y-auto p-8">
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/jobs" element={<Jobs />} />
            <Route path="/applications" element={<Applications />} />
            <Route path="/resumes" element={<Resume />} />
            <Route path="/settings" element={<Settings />} />
          </Routes>
        </div>
      </div>
    </div>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <HashRouter>
        <Layout />
      </HashRouter>
    </QueryClientProvider>
  );
}
