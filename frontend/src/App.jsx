import React, { useState, useEffect, useRef } from 'react';
import Search from './pages/Search';
import DiffViewer from './components/DiffViewer';
import CoverLetters from './pages/CoverLetters';

const API_BASE = import.meta.env.VITE_API_BASE || "http://127.0.0.1:8000";

export default function App() {
  const [activeTab, setActiveTab] = useState('overview');
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [stats, setStats] = useState({
    total_jobs: 0,
    applied: 0,
    interviews: 0,
    offers: 0,
    total_applications: 0,
    preparing: 0,
    rejected: 0,
    submitted: 0
  });
  
  const [jobs, setJobs] = useState([]);
  const [jobFilter, setJobFilter] = useState('all');
  const [applications, setApplications] = useState([]);
  const [resumes, setResumes] = useState([]);
  const [settings, setSettings] = useState({
    ats_min_score: 60,
    auto_submit_enabled: false,
    require_manual_review: true,
    scheduler_interval_minutes: 60,
    openai_api_key: "",
    gemini_api_key: "",
  });

  const [loading, setLoading] = useState(false);
  const [agentRunning, setAgentRunning] = useState(false);
  const [notification, setNotification] = useState(null);
  
  // Modals / Details
  const [selectedJob, setSelectedJob] = useState(null);
  const [selectedApp, setSelectedApp] = useState(null);
  const [selectedResume, setSelectedResume] = useState(null);
  const [resumeVersions, setResumeVersions] = useState([]);
  const [selectedVersion, setSelectedVersion] = useState(null);

  // File Upload Ref
  const fileInputRef = useRef(null);

  // Automation agent state
  const [automation, setAutomation] = useState({
    status: 'idle',
    logs: [],
    progress: { total: 0, done: 0, succeeded: 0, failed: 0, captcha: 0 },
    current_job: null,
    stop_requested: false,
  });
  const automationPollRef = useRef(null);

  const fetchAutomation = async () => {
    try {
      const resp = await fetch(`${API_BASE}/automation/status`);
      if (resp.ok) setAutomation(await resp.json());
    } catch (err) {
      console.error('Error fetching automation status:', err);
    }
  };

  const startAutomation = async () => {
    try {
      const resp = await fetch(`${API_BASE}/automation/start`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({}) });
      if (resp.ok) {
        showNotification('Automation started - applying to ready applications.', 'info');
        setAutomation((a) => ({ ...a, status: 'running' }));
        fetchAutomation();
      } else {
        const d = await resp.json().catch(() => ({}));
        showNotification(d.detail || 'Could not start automation.', 'error');
      }
    } catch (err) {
      showNotification('Error connecting to automation service.', 'error');
    }
  };

  const stopAutomation = async () => {
    try {
      await fetch(`${API_BASE}/automation/stop`, { method: 'POST' });
      showNotification('Stop requested - automation will halt after the current application.', 'info');
    } catch (err) {
      showNotification('Error sending stop signal.', 'error');
    }
  };

  const resumeAutomation = async () => {
    try {
      await fetch(`${API_BASE}/automation/resume`, { method: 'POST' });
      showNotification('Resume sent - continuing past manual review.', 'info');
    } catch (err) {
      showNotification('Error sending resume signal.', 'error');
    }
  };

  // Scheduler state
  const [schedulerStatus, setSchedulerStatus] = useState({
    is_running: false,
    interval_minutes: 60,
    auto_submit_enabled: false,
    next_run: null,
    last_run: null,
  });
  const [schedulerRuns, setSchedulerRuns] = useState([]);
  const [expandedRun, setExpandedRun] = useState(null);

  const fetchSchedulerStatus = async () => {
    try {
      const r = await fetch(`${API_BASE}/scheduler/status`);
      if (r.ok) setSchedulerStatus(await r.json());
    } catch (err) {
      console.error('Error fetching scheduler status:', err);
    }
  };

  const fetchSchedulerRuns = async () => {
    try {
      const r = await fetch(`${API_BASE}/scheduler/runs`);
      if (r.ok) setSchedulerRuns(await r.json());
    } catch (err) {
      console.error('Error fetching scheduler runs:', err);
    }
  };

  const runSchedulerNow = async () => {
    try {
      const r = await fetch(`${API_BASE}/scheduler/run-now`, { method: 'POST' });
      if (r.ok) {
        showNotification('Scheduler run triggered.', 'info');
        fetchSchedulerStatus();
      } else {
        showNotification('Could not trigger scheduler (is the server running?).', 'error');
      }
    } catch (err) {
      showNotification('Error triggering scheduler.', 'error');
    }
  };

  // Show notification toast helper
  const showNotification = (message, type = 'success') => {
    setNotification({ message, type });
    setTimeout(() => setNotification(null), 5000);
  };

  // Fetch all dashboard stats
  const fetchStats = async () => {
    try {
      const summaryResp = await fetch(`${API_BASE}/jobs/stats/summary`);
      const dashResp = await fetch(`${API_BASE}/dashboard/stats`);
      
      if (summaryResp.ok && dashResp.ok) {
        const summary = await summaryResp.json();
        const dash = await dashResp.json();
        setStats({
          ...summary,
          ...dash
        });
      }
    } catch (err) {
      console.error("Error fetching stats:", err);
    }
  };

  // Fetch jobs
  const fetchJobs = async () => {
    try {
      const resp = await fetch(`${API_BASE}/jobs/`);
      if (resp.ok) {
        const data = await resp.json();
        setJobs(data);
      }
    } catch (err) {
      console.error("Error fetching jobs:", err);
    }
  };

  // Fetch applications
  const fetchApplications = async () => {
    try {
      const resp = await fetch(`${API_BASE}/applications/`);
      if (resp.ok) {
        const data = await resp.json();
        setApplications(data);
      }
    } catch (err) {
      console.error("Error fetching applications:", err);
    }
  };

  // Fetch resumes
  const fetchResumes = async () => {
    try {
      const resp = await fetch(`${API_BASE}/resumes/`);
      if (resp.ok) {
        const data = await resp.json();
        setResumes(data);
      }
    } catch (err) {
      console.error("Error fetching resumes:", err);
    }
  };

  // Load all initial data
  useEffect(() => {
    setLoading(true);
    Promise.all([fetchStats(), fetchJobs(), fetchApplications(), fetchResumes()])
      .finally(() => setLoading(false));
  }, []);

  // Poll automation status while on the Automation tab
  useEffect(() => {
    if (activeTab !== 'automation') return;
    fetchAutomation();
    fetchApplications();
    automationPollRef.current = setInterval(() => {
      fetchAutomation();
      fetchApplications();
    }, 1500);
    return () => clearInterval(automationPollRef.current);
  }, [activeTab]);

  // Poll scheduler status/runs while on the Scheduler tab
  useEffect(() => {
    if (activeTab !== 'scheduler') return;
    fetchSchedulerStatus();
    fetchSchedulerRuns();
    const id = setInterval(() => {
      fetchSchedulerStatus();
      fetchSchedulerRuns();
    }, 2000);
    return () => clearInterval(id);
  }, [activeTab]);

  // Run agent manually
  const runAgent = async () => {
    setAgentRunning(true);
    showNotification("Agent job search & scoring run started in background...", "info");
    try {
      const resp = await fetch(`${API_BASE}/jobs/run-agent`, { method: 'POST' });
      if (resp.ok) {
        showNotification("Agent completed search and match-scoring!", "success");
        fetchStats();
        fetchJobs();
        fetchApplications();
      } else {
        showNotification("Agent execution failed.", "error");
      }
    } catch (err) {
      showNotification("Error connecting to backend agent.", "error");
    } finally {
      setAgentRunning(false);
    }
  };

  // Run ATS ranking against the default resume (rank + reject below threshold)
  const runAtsRanking = async () => {
    const def = resumes.find(r => r.is_default) || resumes[0];
    if (!def) {
      showNotification("Upload a resume first to rank jobs by ATS match.", "error");
      return;
    }
    setLoading(true);
    showNotification("ATS engine is ranking jobs against your resume...", "info");
    try {
      const resp = await fetch(`${API_BASE}/ats/rank`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ resume_id: def.id }),
      });
      if (resp.ok) {
        const data = await resp.json();
        showNotification(
          `ATS ranking complete: ${data.count} matched, ${data.rejected_count} rejected below threshold.`,
          'success'
        );
        fetchJobs();
      } else {
        showNotification("ATS ranking failed.", "error");
      }
    } catch (err) {
      showNotification("Error connecting to ATS engine.", "error");
    } finally {
      setLoading(false);
    }
  };

  // Upload Resume
  const handleResumeUpload = async (e) => {
    const file = e.target.files[0];
    if (!file) return;

    const formData = new FormData();
    formData.append("file", file);
    formData.append("title", file.name.replace(/\.[^/.]+$/, ""));

    setLoading(true);
    try {
      const resp = await fetch(`${API_BASE}/resumes/upload`, {
        method: "POST",
        body: formData,
      });
      if (resp.ok) {
        showNotification("Resume uploaded and parsed successfully!", "success");
        fetchResumes();
      } else {
        const errData = await resp.json();
        showNotification(`Upload failed: ${errData.detail || "Unknown error"}`, "error");
      }
    } catch (err) {
      showNotification("Error uploading resume.", "error");
    } finally {
      setLoading(false);
      e.target.value = null; // Reset input
    }
  };

  // Delete Resume
  const deleteResume = async (id) => {
    if (!confirm("Are you sure you want to delete this resume?")) return;
    try {
      const resp = await fetch(`${API_BASE}/resumes/${id}`, { method: "DELETE" });
      if (resp.ok) {
        showNotification("Resume deleted.", "success");
        fetchResumes();
      }
    } catch (err) {
      showNotification("Failed to delete resume.", "error");
    }
  };

  // Set default resume
  const setDefaultResume = async (id) => {
    try {
      const resp = await fetch(`${API_BASE}/resumes/${id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ is_default: true }),
      });
      if (resp.ok) {
        showNotification("Default resume updated.", "success");
        fetchResumes();
      }
    } catch (err) {
      showNotification("Failed to set default resume.", "error");
    }
  };

  const viewResumeDetails = async (resume) => {
    setSelectedResume(resume);
    setResumeVersions([]);
    try {
      const resp = await fetch(`${API_BASE}/resumes/${resume.id}/versions`);
      if (resp.ok) {
        const data = await resp.json();
        setResumeVersions(data);
      }
    } catch (err) {
      console.error("Error fetching resume versions:", err);
    }
  };

  const generateResumeVersion = async (resumeId, jobId = null) => {
    setLoading(true);
    try {
      const resp = await fetch(`${API_BASE}/resumes/generate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ resume_id: resumeId, job_id: jobId }),
      });
      if (resp.ok) {
        showNotification("Resume version generated successfully!", "success");
        viewResumeDetails(selectedResume);
        fetchResumes();
      } else {
        const errData = await resp.json();
        showNotification(`Generation failed: ${errData.detail || "Unknown error"}`, "error");
      }
    } catch (err) {
      showNotification("Error generating resume.", "error");
    } finally {
      setLoading(false);
    }
  };

  const tailorResume = async (resumeId, jobId) => {
    setLoading(true);
    try {
      const resp = await fetch(`${API_BASE}/resumes/tailor`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ resume_id: resumeId, job_id: jobId }),
      });
      if (resp.ok) {
        const data = await resp.json();
        showNotification(`Tailored resume v${data.version_num} generated successfully!`, "success");
        viewResumeDetails(selectedResume);
        fetchResumes();
      } else {
        const errData = await resp.json();
        showNotification(`Tailoring failed: ${errData.detail || "Unknown error"}`, "error");
      }
    } catch (err) {
      showNotification("Error tailoring resume.", "error");
    } finally {
      setLoading(false);
    }
  };

  const downloadResume = async (versionId, type) => {
    try {
      const resp = await fetch(`${API_BASE}/resumes/versions/${versionId}/download/${type}`);
      if (resp.ok) {
        const blob = await resp.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `resume_v${versionId}.${type === 'pdf' ? 'pdf' : 'tex'}`;
        document.body.appendChild(a);
        a.click();
        window.URL.revokeObjectURL(url);
        document.body.removeChild(a);
      } else {
        showNotification(`Download failed: ${type} not available`, "error");
      }
    } catch (err) {
      showNotification("Error downloading file.", "error");
    }
  };

  const previewResume = async (versionId) => {
    try {
      const resp = await fetch(`${API_BASE}/resumes/versions/${versionId}/preview`);
      if (resp.ok) {
        const data = await resp.json();
        alert(`Version ${data.version_num} Preview:\n\n${data.content?.substring(0, 500) || 'No content'}...`);
      } else {
        showNotification("Preview failed.", "error");
      }
    } catch (err) {
      showNotification("Error loading preview.", "error");
    }
  };

  // Prepare tailored application
  const prepareApplication = async (jobId) => {
    const defaultRes = resumes.find(r => r.is_default) || resumes[0];
    if (!defaultRes) {
      showNotification("Please upload a resume first!", "error");
      return;
    }

    setLoading(true);
    try {
      const resp = await fetch(`${API_BASE}/applications/prepare`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          job_id: jobId,
          resume_id: defaultRes.id
        })
      });
      if (resp.ok) {
        showNotification("Application files prepared & tailored successfully!", "success");
        fetchStats();
        fetchJobs();
        fetchApplications();
      } else {
        showNotification("Failed to prepare application.", "error");
      }
    } catch (err) {
      showNotification("Error preparing application.", "error");
    } finally {
      setLoading(false);
    }
  };

  // Submit Application manually
  const submitApplication = async (appId) => {
    setLoading(true);
    try {
      const resp = await fetch(`${API_BASE}/applications/${appId}/submit`, { method: "POST" });
      if (resp.ok) {
        showNotification("Application marked as submitted successfully!", "success");
        fetchStats();
        fetchApplications();
      } else {
        showNotification("Failed to mark as submitted.", "error");
      }
    } catch (err) {
      showNotification("Error submitting application.", "error");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex h-screen overflow-hidden">
      {/* Toast Notification */}
      {notification && (
        <div className={`fixed top-6 right-6 z-50 px-5 py-3 rounded-lg shadow-lg border backdrop-blur-md flex items-center gap-3 transition-all duration-300 transform translate-y-0 ${
          notification.type === 'success' ? 'bg-emerald-950/80 border-emerald-500/30 text-emerald-300' :
          notification.type === 'error' ? 'bg-rose-950/80 border-rose-500/30 text-rose-300' :
          'bg-indigo-950/80 border-indigo-500/30 text-indigo-300'
        }`}>
          <span className="w-2 h-2 rounded-full bg-current animate-ping"></span>
          <span className="font-medium text-sm">{notification.message}</span>
        </div>
      )}

      {/* Sidebar Navigation */}
      {/* Mobile Backdrop overlay */}
      {sidebarOpen && (
        <div 
          className="fixed inset-0 z-40 bg-black/60 backdrop-blur-sm md:hidden transition-all duration-300"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      <aside className={`fixed md:relative top-0 bottom-0 left-0 z-50 w-64 glass-panel border-r border-white/5 flex flex-col justify-between shrink-0 transition-transform duration-300 transform md:transform-none ${
        sidebarOpen ? 'translate-x-0' : '-translate-x-full md:translate-x-0'
      }`}>
        <div>
          {/* Logo Brand */}
          <div className="p-6 border-b border-white/5 flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-tr from-indigo-500 to-purple-600 flex items-center justify-center font-bold text-lg text-white shadow-lg shadow-indigo-500/20">
              J
            </div>
            <div className="flex-1 flex items-center justify-between">
              <div>
                <h1 className="font-bold text-lg leading-tight bg-gradient-to-r from-white via-gray-200 to-indigo-400 bg-clip-text text-transparent">
                  JobAgent
                </h1>
                <span className="text-xs text-indigo-400/80 font-medium">Autonomous AI App</span>
              </div>
              {/* Close button for mobile sidebar */}
              <button 
                onClick={() => setSidebarOpen(false)}
                className="p-1 rounded-lg hover:bg-white/5 text-gray-400 md:hidden cursor-pointer"
              >
                <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
                  <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            </div>
          </div>

          {/* Navigation Links */}
          <nav className="p-4 space-y-1">
            {[
              { id: 'overview', label: 'Overview', icon: 'M4 5a1 1 0 011-1h14a1 1 0 011 1v2a1 1 0 01-1 1H5a1 1 0 01-1-1V5zM4 13a1 1 0 011-1h6a1 1 0 011 1v6a1 1 0 01-1 1H5a1 1 0 01-1-1v-6zM16 13a1 1 0 011-1h2a1 1 0 011 1v6a1 1 0 01-1 1h-2a1 1 0 01-1-1v-6z' },
              { id: 'search', label: 'Search Agent', icon: 'M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z' },
              { id: 'jobs', label: 'Discovered Jobs', icon: 'M21 13.255A23.931 23.931 0 0112 15c-3.183 0-6.22-.62-9-1.745M16 6V4a2 2 0 00-2-2h-4a2 2 0 00-2 2v2m4 6h.01M5 20h14a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z' },
              { id: 'applications', label: 'Applications', icon: 'M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z' },
              { id: 'resumes', label: 'Resumes', icon: 'M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z' },
              { id: 'cover-letters', label: 'Cover Letters', icon: 'M3 8l7.89 5.26a2 2 0 002.22 0L21 8M5 19h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z' },
              { id: 'automation', label: 'Automation', icon: 'M14.752 11.168l-3.197-2.132A1 1 0 0010 9.87v4.263a1 1 0 001.555.832l3.197-2.132a1 1 0 000-1.664z M21 12a9 9 0 11-18 0 9 9 0 0118 0z' },
              { id: 'scheduler', label: 'Scheduler', icon: 'M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z' },
              { id: 'settings', label: 'Settings', icon: 'M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z' }
            ].map(tab => (
              <button
                key={tab.id}
                onClick={() => {
                  setActiveTab(tab.id);
                  setSidebarOpen(false);
                }}
                className={`w-full flex items-center gap-3 px-4 py-3 rounded-lg font-medium text-sm transition-all duration-200 ${
                  activeTab === tab.id
                    ? 'bg-indigo-600/10 border-l-2 border-indigo-500 text-indigo-400'
                    : 'text-gray-400 hover:bg-white/5 hover:text-gray-200'
                }`}
              >
                <svg className="w-5 h-5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
                  <path strokeLinecap="round" strokeLinejoin="round" d={tab.icon} />
                </svg>
                {tab.label}
              </button>
            ))}
          </nav>
        </div>

        {/* User Info Bottom Panel */}
        <div className="p-4 border-t border-white/5 flex items-center gap-3">
          <div className="w-10 h-10 rounded-full bg-gradient-to-tr from-purple-500 to-indigo-500 flex items-center justify-center font-bold text-white shadow-inner">
            JS
          </div>
          <div>
            <h4 className="font-semibold text-sm leading-tight">Job Seeker</h4>
            <span className="text-xs text-gray-500">ID: 1 (Default)</span>
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <main className="flex-1 flex flex-col min-w-0 bg-[#07070b]">
        {/* Top Header */}
        <header className="h-16 border-b border-white/5 flex items-center justify-between px-4 md:px-8 bg-black/10 shrink-0">
          <div className="flex items-center gap-3 md:gap-4 min-w-0">
            {/* Hamburger button for mobile */}
            <button 
              onClick={() => setSidebarOpen(true)}
              className="p-2 rounded-lg hover:bg-white/5 text-gray-400 md:hidden cursor-pointer"
            >
              <svg className="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
                <path strokeLinecap="round" strokeLinejoin="round" d="M4 6h16M4 12h16M4 18h16" />
              </svg>
            </button>
            <span className="font-medium text-sm text-gray-400 uppercase tracking-wider truncate">{activeTab}</span>
            {loading && (
              <div className="flex items-center gap-2 text-xs text-indigo-400 bg-indigo-950/40 border border-indigo-500/20 px-2 py-0.5 rounded-full shrink-0">
                <span className="w-1.5 h-1.5 rounded-full bg-indigo-400 animate-pulse"></span>
                Processing...
              </div>
            )}
          </div>

          <div className="flex items-center gap-3 md:gap-6 shrink-0">
            <div className="flex items-center gap-2">
              <span className="w-2 h-2 md:w-2.5 md:h-2.5 rounded-full bg-emerald-500 text-emerald-500 shadow-lg shadow-emerald-500/40 animate-pulse"></span>
              <span className="text-xs text-gray-300 font-medium hidden sm:inline">Backend Connected</span>
            </div>
            <button
              onClick={runAgent}
              disabled={agentRunning}
              className={`glow-btn px-3 py-1.5 md:px-4 md:py-1.5 rounded-lg text-[10px] md:text-xs font-semibold shadow-lg transition-all ${
                agentRunning 
                  ? 'bg-indigo-950 border border-indigo-700/30 text-indigo-400 cursor-not-allowed'
                  : 'bg-gradient-to-r from-indigo-600 to-purple-600 text-white shadow-indigo-600/10 hover:shadow-indigo-600/25'
              }`}
            >
              {agentRunning ? 'Searching...' : 'Run Agent'}
            </button>
          </div>
        </header>

        {/* Dashboard Grid scrollable container */}
        <div className="flex-1 overflow-y-auto p-8">
          
          {/* TAB 1: OVERVIEW */}
          {activeTab === 'overview' && (
            <div className="space-y-8 animate-fadeIn">
              
              {/* Highlight Intro */}
              <div className="glass-panel p-6 rounded-2xl relative overflow-hidden">
                <div className="absolute right-0 top-0 w-96 h-96 bg-indigo-500/5 blur-[100px] pointer-events-none rounded-full"></div>
                <div className="absolute left-1/3 bottom-0 w-80 h-80 bg-purple-500/5 blur-[100px] pointer-events-none rounded-full"></div>
                
                <h2 className="text-2xl font-bold mb-2">Welcome to JobAgent Dashboard</h2>
                <p className="text-gray-400 text-sm max-w-xl">
                  An autonomous AI platform that polls job listings, matches them to your experience using ATS scoring, generates tailored resumes, and helps submit cover letters.
                </p>
              </div>

              {/* Stats Cards */}
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
                {[
                  { label: 'Jobs Discovered', value: stats.total_jobs, color: 'from-blue-500 to-cyan-500' },
                  { label: 'Applications Ready', value: stats.preparing + stats.submitted, color: 'from-amber-500 to-orange-500' },
                  { label: 'Submitted Apps', value: stats.applied || stats.submitted, color: 'from-emerald-500 to-teal-500' },
                  { label: 'Interviews/Offers', value: stats.interviews + stats.offers, color: 'from-purple-500 to-pink-500' }
                ].map((stat, i) => (
                  <div key={i} className="glass-panel p-6 rounded-xl relative overflow-hidden">
                    <span className="text-sm font-semibold text-gray-400 block mb-2">{stat.label}</span>
                    <div className="flex items-baseline gap-2">
                      <span className="text-3xl font-bold tracking-tight">{stat.value}</span>
                    </div>
                    <div className={`absolute bottom-0 left-0 w-full h-1 bg-gradient-to-r ${stat.color}`}></div>
                  </div>
                ))}
              </div>

              {/* ATS Match Overview */}
              {stats.ats_scored > 0 && (
                <div className="glass-panel p-6 rounded-xl">
                  <div className="flex items-center justify-between mb-4">
                    <h3 className="text-lg font-bold text-gray-200">ATS Match Overview</h3>
                    <span className="text-xs text-gray-400">
                      threshold ≥ {stats.ats_threshold}%
                    </span>
                  </div>
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                    <div className="rounded-lg bg-emerald-950/30 border border-emerald-500/20 p-4 text-center">
                      <div className="text-2xl font-bold text-emerald-400">{stats.ats_matched}</div>
                      <div className="text-xs text-gray-400 mt-1">Matched</div>
                    </div>
                    <div className="rounded-lg bg-rose-950/30 border border-rose-500/20 p-4 text-center">
                      <div className="text-2xl font-bold text-rose-400">{stats.ats_rejected}</div>
                      <div className="text-xs text-gray-400 mt-1">Rejected</div>
                    </div>
                    <div className="rounded-lg bg-indigo-950/30 border border-indigo-500/20 p-4 text-center">
                      <div className="text-2xl font-bold text-indigo-400">{stats.ats_scored}</div>
                      <div className="text-xs text-gray-400 mt-1">Scored</div>
                    </div>
                    <div className="rounded-lg bg-slate-800/40 border border-white/10 p-4 text-center">
                      <div className="text-2xl font-bold text-gray-300">{stats.ats_unscored}</div>
                      <div className="text-xs text-gray-400 mt-1">Unscored</div>
                    </div>
                  </div>
                </div>
              )}

              {/* Grid 2-cols for Recent Actions / Agent Status */}
              <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
                
                {/* Left: Quick Actions Panel */}
                <div className="lg:col-span-2 glass-panel p-6 rounded-xl space-y-6">
                  <h3 className="text-lg font-bold border-b border-white/5 pb-3">Quick Actions</h3>
                  
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <button 
                      onClick={() => setActiveTab('resumes')}
                      className="glass-panel glass-panel-hover p-4 rounded-xl text-left flex items-start gap-4"
                    >
                      <div className="p-3 bg-indigo-500/10 rounded-lg text-indigo-400 shrink-0">
                        <svg className="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
                          <path strokeLinecap="round" strokeLinejoin="round" d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" />
                        </svg>
                      </div>
                      <div>
                        <h4 className="font-bold text-sm text-gray-200">Upload Resume</h4>
                        <p className="text-xs text-gray-500 mt-1">Provide your details to analyze compatibility.</p>
                      </div>
                    </button>

                    <button 
                      onClick={runAgent}
                      disabled={agentRunning}
                      className="glass-panel glass-panel-hover p-4 rounded-xl text-left flex items-start gap-4"
                    >
                      <div className="p-3 bg-purple-500/10 rounded-lg text-purple-400 shrink-0">
                        <svg className="w-6 h-6 animate-pulse" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
                          <path strokeLinecap="round" strokeLinejoin="round" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
                        </svg>
                      </div>
                      <div>
                        <h4 className="font-bold text-sm text-gray-200">Scan & Match Jobs</h4>
                        <p className="text-xs text-gray-500 mt-1">Execute scrapers and ATS scoring routines.</p>
                      </div>
                    </button>
                  </div>

                  {/* Settings overview */}
                  <div className="bg-white/2 border border-white/5 rounded-xl p-4 flex justify-between items-center text-sm text-gray-400">
                    <div className="flex items-center gap-2">
                      <span className="w-2 h-2 rounded-full bg-indigo-400"></span>
                      <span>Auto-Submit: <strong className="text-gray-200">{settings.auto_submit_enabled ? "Enabled" : "Disabled (Manual)"}</strong></span>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="w-2 h-2 rounded-full bg-purple-400"></span>
                      <span>Minimum Match: <strong className="text-gray-200">{settings.ats_min_score}%</strong></span>
                    </div>
                    <button 
                      onClick={() => setActiveTab('settings')}
                      className="text-xs text-indigo-400 hover:underline"
                    >
                      Edit Config
                    </button>
                  </div>
                </div>

                {/* Right: Active Resume Overview */}
                <div className="glass-panel p-6 rounded-xl flex flex-col justify-between">
                  <div>
                    <h3 className="text-lg font-bold border-b border-white/5 pb-3">Active Profile</h3>
                    {resumes.find(r => r.is_default) ? (
                      <div className="mt-4 space-y-4">
                        <div>
                          <span className="text-xs text-gray-500 uppercase font-medium">Filename</span>
                          <p className="text-sm font-semibold text-gray-200 truncate mt-0.5">
                            {resumes.find(r => r.is_default).file_name}
                          </p>
                        </div>
                        <div>
                          <span className="text-xs text-gray-500 uppercase font-medium">Extracted Skills</span>
                          <div className="flex flex-wrap gap-1.5 mt-2">
                             {(resumes.find(r => r.is_default).skills || []).slice(0, 8).map((skill, index) => (
                              <span key={index} className="text-xs bg-indigo-950/40 border border-indigo-800/30 text-indigo-300 px-2 py-0.5 rounded-md font-medium">
                                {skill}
                              </span>
                            ))}
                            {(resumes.find(r => r.is_default).skills?.length > 8) && (
                              <span className="text-xs text-gray-500 font-medium self-center pl-1">
                                +{resumes.find(r => r.is_default).skills.length - 8} more
                              </span>
                            )}
                          </div>
                        </div>
                      </div>
                    ) : (
                      <div className="mt-8 text-center text-gray-500 py-6">
                        <p className="text-sm">No default resume uploaded yet.</p>
                        <button 
                          onClick={() => setActiveTab('resumes')}
                          className="mt-4 text-xs bg-indigo-600 hover:bg-indigo-700 text-white font-medium px-4 py-2 rounded-lg"
                        >
                          Upload Resume
                        </button>
                      </div>
                    )}
                  </div>

                  {resumes.find(r => r.is_default) && (
                    <button 
                      onClick={() => setActiveTab('resumes')}
                      className="w-full text-center text-xs text-indigo-400 border border-indigo-500/20 hover:border-indigo-500/40 px-4 py-2 rounded-lg transition-all mt-4"
                    >
                      Manage Resumes
                    </button>
                  )}
                </div>

              </div>

            </div>
          )}

          {/* TAB: SEARCH AGENT */}
          {activeTab === 'search' && <Search />}

          {/* TAB 2: DISCOVERED JOBS */}
          {activeTab === 'jobs' && (
            <div className="space-y-6 animate-fadeIn">
              <div className="flex justify-between items-center">
                <div>
                  <h2 className="text-2xl font-bold">Discovered Jobs</h2>
                  <p className="text-sm text-gray-400">Scraped job listings waiting for score evaluation and tailoring.</p>
                </div>
                <button
                  onClick={runAgent}
                  disabled={agentRunning}
                  className="bg-indigo-600 hover:bg-indigo-700 text-white px-3 py-1.5 rounded text-sm disabled:opacity-50"
                >
                  {agentRunning ? "Running..." : "Re-Scan & Score Jobs"}
                </button>
                <button
                  onClick={runAtsRanking}
                  disabled={loading}
                  className="bg-emerald-600 hover:bg-emerald-700 text-white px-3 py-1.5 rounded text-sm disabled:opacity-50"
                >
                  {loading ? "Ranking..." : "Run ATS Ranking"}
                </button>
                <select
                  value={jobFilter}
                  onChange={(e) => setJobFilter(e.target.value)}
                  className="bg-slate-800 text-gray-200 border border-white/10 rounded text-sm px-2 py-1.5"
                >
                  <option value="all">All jobs</option>
                  <option value="matched">ATS matched</option>
                  <option value="rejected">ATS rejected</option>
                  <option value="scored">Scored</option>
                  <option value="unscored">Unscored</option>
                </select>
              </div>

              {(() => {
                const matched = (j) => (j.ats_score ?? j.composite_score) >= (j.ats_threshold ?? 60);
                const filteredJobs = jobs.filter((j) => {
                  if (jobFilter === 'all') return true;
                  if (jobFilter === 'matched') return matched(j);
                  if (jobFilter === 'rejected') return j.status === 'rejected';
                  if (jobFilter === 'scored') return (j.ats_score ?? j.composite_score) > 0;
                  if (jobFilter === 'unscored') return !(j.ats_score ?? j.composite_score) > 0;
                  return true;
                });
                return (
              <div className="glass-panel rounded-xl overflow-hidden">
                <table className="w-full border-collapse text-left text-sm">
                  <thead>
                    <tr className="border-b border-white/5 bg-white/2 text-gray-400 font-medium">
                      <th className="p-4">Title & Company</th>
                      <th className="p-4">Location</th>
                      <th className="p-4">Source</th>
                      <th className="p-4 text-center">ATS Match</th>
                      <th className="p-4">Status</th>
                      <th className="p-4 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/5">
                    {filteredJobs.length > 0 ? (
                      filteredJobs.map((job) => (
                        <tr key={job.id} className="hover:bg-white/2 transition-colors">
                          <td className="p-4">
                            <div>
                              <span className="font-semibold text-gray-200 block text-base">{job.title}</span>
                              <span className="text-xs text-gray-400">{job.company_name || 'Demo Board'}</span>
                            </div>
                          </td>
                          <td className="p-4 text-gray-300">
                            {job.location || 'Remote'}
                            {job.remote && <span className="ml-2 text-xs bg-emerald-950/40 text-emerald-400 border border-emerald-500/20 px-1.5 py-0.5 rounded">Remote</span>}
                          </td>
                          <td className="p-4">
                            <span className="text-xs bg-indigo-950/40 text-indigo-400 border border-indigo-500/20 px-2 py-0.5 rounded-full capitalize">
                              {job.source}
                            </span>
                          </td>
                          <td className="p-4 text-center">
                            {(() => {
                              const score = job.ats_score ?? job.composite_score;
                              return score > 0 ? (
                                <div className="inline-block">
                                  <span className={`text-sm font-bold px-2.5 py-1 rounded-md border ${
                                    score >= 80 ? 'bg-emerald-950/40 text-emerald-400 border-emerald-500/30' :
                                    score >= 60 ? 'bg-amber-950/40 text-amber-400 border-amber-500/30' :
                                    'bg-rose-950/40 text-rose-400 border-rose-500/30'
                                  }`}>
                                    {score}%
                                  </span>
                                </div>
                              ) : (
                                <span className="text-xs text-gray-500 font-medium">Unscored</span>
                              );
                            })()}
                          </td>
                          <td className="p-4">
                            <span className={`text-xs px-2 py-0.5 rounded-md font-medium border capitalize ${
                              job.status === 'ready' || job.status === 'applied' ? 'bg-emerald-950/30 text-emerald-400 border-emerald-500/20' :
                              job.status === 'filtered' || job.status === 'rejected' ? 'bg-rose-950/30 text-rose-400 border-rose-500/20' :
                              'bg-indigo-950/30 text-indigo-400 border-indigo-500/20'
                            }`}>
                              {job.status}
                            </span>
                          </td>
                          <td className="p-4 text-right space-x-2">
                            <button
                              onClick={() => setSelectedJob(job)}
                              className="text-xs text-gray-400 hover:text-gray-200 border border-white/10 hover:border-white/20 px-2.5 py-1 rounded transition-all"
                            >
                              Details
                            </button>
                            {job.status === 'discovered' && (
                              <button
                                onClick={() => prepareApplication(job.id)}
                                className="text-xs bg-indigo-600 hover:bg-indigo-700 text-white font-medium px-2.5 py-1 rounded transition-all shadow-md"
                              >
                                Tailor & Apply
                              </button>
                            )}
                          </td>
                        </tr>
                      ))
                    ) : (
                      <tr>
                        <td colSpan="6" className="p-12 text-center text-gray-500 font-medium">
                          No jobs discovered yet. Click Re-Scan to find jobs.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
                );
              })()}
            </div>
          )}

          {/* TAB 3: APPLICATIONS */}
          {activeTab === 'applications' && (
            <div className="space-y-6 animate-fadeIn">
              <div>
                <h2 className="text-2xl font-bold">Applications</h2>
                <p className="text-sm text-gray-400">Manage tailored resumes and cover letters, and review automated submissions.</p>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6">
                {applications.length > 0 ? (
                  applications.map((app) => {
                    const job = jobs.find(j => j.id === app.job_id) || {};
                    return (
                      <div key={app.id} className="glass-panel p-6 rounded-xl flex flex-col justify-between gap-6 relative overflow-hidden">
                        {/* Status bar top */}
                        <div className="flex justify-between items-start">
                          <div>
                            <span className="text-xs text-gray-400 capitalize bg-white/5 border border-white/5 px-2 py-0.5 rounded">
                              ID: #{app.id}
                            </span>
                          </div>
                          <span className={`text-xs px-2 py-0.5 rounded font-semibold border capitalize ${
                            app.status === 'submitted' ? 'bg-emerald-950/40 text-emerald-400 border-emerald-500/20' :
                            app.status === 'ready' ? 'bg-indigo-950/40 text-indigo-400 border-indigo-500/20' :
                            app.status === 'failed' ? 'bg-rose-950/40 text-rose-400 border-rose-500/20' :
                            'bg-amber-950/40 text-amber-400 border-amber-500/20'
                          }`}>
                            {app.status}
                          </span>
                        </div>

                        <div>
                          <h3 className="font-bold text-lg text-gray-200 mt-2 truncate">{job.title || "Software Engineer"}</h3>
                          <p className="text-xs text-gray-500">{job.company_name || "Unknown Company"}</p>
                          
                          <div className="mt-4 space-y-2">
                            <div className="flex justify-between text-xs text-gray-400">
                              <span>Match Score:</span>
                              <span className="font-semibold text-gray-200">{(job.ats_score ?? job.composite_score)}%</span>
                            </div>
                            <div className="flex justify-between text-xs text-gray-400">
                              <span>Prepared At:</span>
                              <span>{new Date(app.created_at).toLocaleDateString()}</span>
                            </div>
                          </div>
                        </div>

                        <div className="border-t border-white/5 pt-4 flex gap-2 justify-end">
                          <button
                            onClick={() => setSelectedApp(app)}
                            className="text-xs text-gray-400 hover:text-gray-200 border border-white/10 hover:border-white/20 px-3 py-1.5 rounded transition-all flex-1 text-center font-medium"
                          >
                            Review Docs
                          </button>
                          {app.status === 'ready' && (
                            <button
                              onClick={() => submitApplication(app.id)}
                              className="text-xs bg-indigo-600 hover:bg-indigo-700 text-white font-medium px-3 py-1.5 rounded transition-all flex-1 text-center shadow-md"
                            >
                              Submit App
                            </button>
                          )}
                        </div>
                      </div>
                    );
                  })
                ) : (
                  <div className="col-span-full glass-panel p-12 text-center text-gray-500 font-medium">
                    No active applications. Select a discovered job and click "Tailor & Apply".
                  </div>
                )}
              </div>
            </div>
          )}

          {/* TAB: AUTOMATION */}
          {activeTab === 'automation' && (
            <div className="space-y-6 animate-fadeIn">
              <div className="flex justify-between items-center">
                <div>
                  <h2 className="text-2xl font-bold">Automation</h2>
                  <p className="text-sm text-gray-400">Playwright agent applies to ready applications, uploads documents, and pauses for manual CAPTCHA review.</p>
                </div>
                <div className="flex gap-2">
                  <button
                    onClick={startAutomation}
                    disabled={automation.status === 'running' || automation.status === 'paused'}
                    className="bg-emerald-600 hover:bg-emerald-700 text-white px-3 py-1.5 rounded text-sm disabled:opacity-50"
                  >
                    {automation.status === 'running' || automation.status === 'paused' ? 'Running...' : 'Start Automation'}
                  </button>
                  <button
                    onClick={resumeAutomation}
                    disabled={automation.status !== 'paused'}
                    className="bg-indigo-600 hover:bg-indigo-700 text-white px-3 py-1.5 rounded text-sm disabled:opacity-50"
                  >
                    Resume Review
                  </button>
                  <button
                    onClick={stopAutomation}
                    disabled={automation.status !== 'running' && automation.status !== 'paused'}
                    className="bg-rose-600 hover:bg-rose-700 text-white px-3 py-1.5 rounded text-sm disabled:opacity-50"
                  >
                    Stop
                  </button>
                </div>
              </div>

              {/* Status + progress */}
              <div className="glass-panel p-6 rounded-xl space-y-4">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <span className={`w-3 h-3 rounded-full ${
                      automation.status === 'running' ? 'bg-emerald-500 animate-pulse' :
                      automation.status === 'paused' ? 'bg-amber-500 animate-pulse' :
                      automation.status === 'completed' ? 'bg-indigo-500' :
                      automation.status === 'stopped' || automation.status === 'error' ? 'bg-rose-500' :
                      'bg-gray-500'
                    }`}></span>
                    <span className="font-semibold text-gray-200 capitalize">{automation.status}</span>
                  </div>
                  {automation.current_job && (
                    <span className="text-xs text-gray-400 truncate max-w-md">
                      {automation.current_job.title} · {automation.current_job.company || ''}
                    </span>
                  )}
                </div>

                <div className="w-full bg-slate-800 rounded-full h-2 overflow-hidden">
                  <div
                    className="bg-gradient-to-r from-indigo-500 to-purple-500 h-2 transition-all"
                    style={{ width: `${automation.progress.total ? Math.round((automation.progress.done / automation.progress.total) * 100) : 0}%` }}
                  ></div>
                </div>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-center">
                  {[
                    ['Done', automation.progress.done, 'text-gray-200'],
                    ['Succeeded', automation.progress.succeeded, 'text-emerald-400'],
                    ['Failed', automation.progress.failed, 'text-rose-400'],
                    ['CAPTCHA', automation.progress.captcha, 'text-amber-400'],
                  ].map(([label, val, color]) => (
                    <div key={label} className="rounded-lg bg-white/5 p-3">
                      <div className={`text-2xl font-bold ${color}`}>{val || 0}</div>
                      <div className="text-xs text-gray-400 mt-1">{label}</div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Live browser logs */}
              <div className="glass-panel p-6 rounded-xl">
                <h3 className="text-lg font-bold text-gray-200 mb-3">Live Browser Logs</h3>
                <div className="bg-black/40 rounded-lg p-4 h-72 overflow-y-auto font-mono text-xs space-y-1 border border-white/5">
                  {automation.logs.length > 0 ? (
                    automation.logs.map((l, i) => (
                      <div key={i} className={
                        l.level === 'error' ? 'text-rose-400' :
                        l.level === 'warning' ? 'text-amber-400' :
                        l.level === 'success' ? 'text-emerald-400' :
                        'text-gray-300'
                      }>
                        <span className="text-gray-600">[{l.ts}]</span> {l.message}
                      </div>
                    ))
                  ) : (
                    <div className="text-gray-600">No logs yet. Start the agent to see live activity.</div>
                  )}
                </div>
              </div>

              {/* Application history */}
              <div className="glass-panel rounded-xl overflow-hidden">
                <div className="p-4 border-b border-white/5">
                  <h3 className="font-bold text-gray-200">Application History</h3>
                </div>
                <table className="w-full border-collapse text-left text-sm">
                  <thead>
                    <tr className="border-b border-white/5 bg-white/2 text-gray-400 font-medium">
                      <th className="p-4">Job</th>
                      <th className="p-4">Automation</th>
                      <th className="p-4">CAPTCHA</th>
                      <th className="p-4">Review</th>
                      <th className="p-4">Screenshot</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/5">
                    {applications.length > 0 ? (
                      applications.map((app) => {
                        const job = jobs.find((j) => j.id === app.job_id) || {};
                        const shot = (app.screenshot_paths && app.screenshot_paths[app.screenshot_paths.length - 1]) || null;
                        const shotFile = shot ? shot.split('/').pop() : null;
                        return (
                          <tr key={app.id} className="hover:bg-white/2 transition-colors">
                            <td className="p-4">
                              <div className="font-semibold text-gray-200">{job.title || `#${app.job_id}`}</div>
                              <div className="text-xs text-gray-400">{job.company_name || 'Unknown'}</div>
                            </td>
                            <td className="p-4">
                              <span className={`text-xs px-2 py-0.5 rounded font-medium border capitalize ${
                                app.automation_status === 'submitted' ? 'bg-emerald-950/30 text-emerald-400 border-emerald-500/20' :
                                app.automation_status === 'failed' ? 'bg-rose-950/30 text-rose-400 border-rose-500/20' :
                                app.automation_status === 'captcha_paused' || app.automation_status === 'reviewing' ? 'bg-amber-950/30 text-amber-400 border-amber-500/20' :
                                'bg-indigo-950/30 text-indigo-400 border-indigo-500/20'
                              }`}>
                                {app.automation_status || app.status}
                              </span>
                            </td>
                            <td className="p-4 text-center">
                              {app.captcha_detected ? <span className="text-amber-400 text-xs font-semibold">Yes</span> : <span className="text-gray-600 text-xs">—</span>}
                            </td>
                            <td className="p-4 text-center">
                              {app.review_required ? <span className="text-amber-400 text-xs font-semibold">Required</span> : <span className="text-gray-600 text-xs">—</span>}
                            </td>
                            <td className="p-4">
                              {shotFile ? (
                                <a href={`${API_BASE}/automation/screenshots/${shotFile}`} target="_blank" rel="noopener noreferrer" className="text-indigo-400 hover:underline text-xs">
                                  View
                                </a>
                              ) : (
                                <span className="text-gray-600 text-xs">—</span>
                              )}
                            </td>
                          </tr>
                        );
                      })
                    ) : (
                      <tr>
                        <td colSpan="5" className="p-12 text-center text-gray-500 font-medium">
                          No applications yet.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* TAB: SCHEDULER */}
          {activeTab === 'scheduler' && (
            <div className="space-y-6 animate-fadeIn">
              <div className="flex justify-between items-center">
                <div>
                  <h2 className="text-2xl font-bold">Scheduler</h2>
                  <p className="text-sm text-gray-400">Hourly pipeline: search jobs, run ATS, tailor resumes, generate cover letters, queue applications, and retry failures.</p>
                </div>
                <button
                  onClick={runSchedulerNow}
                  disabled={schedulerStatus.is_running}
                  className="bg-emerald-600 hover:bg-emerald-700 text-white px-3 py-1.5 rounded text-sm disabled:opacity-50"
                >
                  {schedulerStatus.is_running ? 'Running...' : 'Run Now'}
                </button>
              </div>

              {/* Status */}
              <div className="glass-panel p-6 rounded-xl grid grid-cols-2 md:grid-cols-4 gap-4">
                {[
                  ['Status', schedulerStatus.is_running ? 'Running' : 'Idle', schedulerStatus.is_running ? 'text-emerald-400' : 'text-gray-300'],
                  ['Interval', `${schedulerStatus.interval_minutes} min`, 'text-gray-300'],
                  ['Auto-submit', schedulerStatus.auto_submit_enabled ? 'On' : 'Off', schedulerStatus.auto_submit_enabled ? 'text-amber-400' : 'text-gray-400'],
                  ['Next run', schedulerStatus.next_run ? new Date(schedulerStatus.next_run).toLocaleTimeString() : '—', 'text-gray-300'],
                ].map(([label, val, color]) => (
                  <div key={label} className="rounded-lg bg-white/5 p-3">
                    <div className={`text-lg font-bold ${color}`}>{val}</div>
                    <div className="text-xs text-gray-400 mt-1">{label}</div>
                  </div>
                ))}
              </div>

              {/* Last run summary */}
              {schedulerStatus.last_run && (
                <div className="glass-panel p-6 rounded-xl space-y-3">
                  <h3 className="font-bold text-gray-200">Last Run</h3>
                  <div className="flex items-center gap-3">
                    <span className={`text-xs px-2 py-0.5 rounded font-semibold border capitalize ${
                      schedulerStatus.last_run.status === 'completed' ? 'bg-emerald-950/30 text-emerald-400 border-emerald-500/20' :
                      schedulerStatus.last_run.status === 'error' ? 'bg-rose-950/30 text-rose-400 border-rose-500/20' :
                      'bg-indigo-950/30 text-indigo-400 border-indigo-500/20'
                    }`}>{schedulerStatus.last_run.status}</span>
                    <span className="text-xs text-gray-400">
                      {schedulerStatus.last_run.started_at ? new Date(schedulerStatus.last_run.started_at).toLocaleString() : ''}
                    </span>
                  </div>
                  <div className="grid grid-cols-3 md:grid-cols-6 gap-3 text-center">
                    {[
                      ['Found', schedulerStatus.last_run.total_found],
                      ['Stored', schedulerStatus.last_run.total_stored],
                      ['Matched', schedulerStatus.last_run.total_matched],
                      ['Queued', schedulerStatus.last_run.total_queued],
                      ['Retried', schedulerStatus.last_run.total_retried],
                      ['Failed', schedulerStatus.last_run.total_failed],
                    ].map(([label, val]) => (
                      <div key={label} className="rounded-lg bg-white/5 p-2">
                        <div className="text-xl font-bold text-gray-200">{val || 0}</div>
                        <div className="text-xs text-gray-400 mt-1">{label}</div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Run history */}
              <div className="glass-panel rounded-xl overflow-hidden">
                <div className="p-4 border-b border-white/5">
                  <h3 className="font-bold text-gray-200">Run History</h3>
                </div>
                <table className="w-full border-collapse text-left text-sm">
                  <thead>
                    <tr className="border-b border-white/5 bg-white/2 text-gray-400 font-medium">
                      <th className="p-4">Started</th>
                      <th className="p-4">Status</th>
                      <th className="p-4">Matched</th>
                      <th className="p-4">Queued</th>
                      <th className="p-4">Failed</th>
                      <th className="p-4">Logs</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/5">
                    {schedulerRuns.length > 0 ? (
                      schedulerRuns.map((run) => (
                        <React.Fragment key={run.id}>
                          <tr className="hover:bg-white/2 transition-colors cursor-pointer" onClick={() => setExpandedRun(expandedRun === run.id ? null : run.id)}>
                            <td className="p-4 text-gray-300">{run.started_at ? new Date(run.started_at).toLocaleString() : '—'}</td>
                            <td className="p-4">
                              <span className={`text-xs px-2 py-0.5 rounded font-semibold border capitalize ${
                                run.status === 'completed' ? 'bg-emerald-950/30 text-emerald-400 border-emerald-500/20' :
                                run.status === 'error' ? 'bg-rose-950/30 text-rose-400 border-rose-500/20' :
                                'bg-indigo-950/30 text-indigo-400 border-indigo-500/20'
                              }`}>{run.status}</span>
                            </td>
                            <td className="p-4 text-center text-gray-300">{run.total_matched || 0}</td>
                            <td className="p-4 text-center text-gray-300">{run.total_queued || 0}</td>
                            <td className="p-4 text-center text-gray-300">{run.total_failed || 0}</td>
                            <td className="p-4 text-center">
                              <button className="text-indigo-400 hover:underline text-xs">
                                {expandedRun === run.id ? 'Hide' : 'View'}
                              </button>
                            </td>
                          </tr>
                          {expandedRun === run.id && (
                            <tr>
                              <td colSpan="6" className="p-4 bg-black/30">
                                <div className="font-mono text-xs space-y-1 max-h-64 overflow-y-auto">
                                  {(run.logs && run.logs.length > 0) ? (
                                    run.logs.map((l, i) => (
                                      <div key={i} className={
                                        l.level === 'error' ? 'text-rose-400' :
                                        l.level === 'warning' ? 'text-amber-400' :
                                        l.level === 'success' ? 'text-emerald-400' :
                                        'text-gray-400'
                                      }>
                                        <span className="text-gray-600">[{l.ts}]</span> {l.message}
                                      </div>
                                    ))
                                  ) : (
                                    <div className="text-gray-600">No logs.</div>
                                  )}
                                </div>
                              </td>
                            </tr>
                          )}
                        </React.Fragment>
                      ))
                    ) : (
                      <tr>
                        <td colSpan="6" className="p-12 text-center text-gray-500 font-medium">
                          No scheduler runs yet.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* TAB 4: RESUMES */}
          {activeTab === 'resumes' && (
            <div className="space-y-8 animate-fadeIn">
              <div className="flex justify-between items-center">
                <div>
                  <h2 className="text-2xl font-bold">Resumes</h2>
                  <p className="text-sm text-gray-400">Upload PDF or DOCX resumes to extract skills and run job matching.</p>
                </div>
                <div>
                  <input
                    type="file"
                    ref={fileInputRef}
                    onChange={handleResumeUpload}
                    accept=".pdf,.docx,.doc"
                    className="hidden"
                  />
                  <button
                    onClick={() => fileInputRef.current.click()}
                    className="glow-btn px-4 py-2 bg-gradient-to-r from-indigo-600 to-purple-600 text-white rounded-lg text-sm font-semibold shadow shadow-indigo-600/10 hover:shadow-indigo-600/25"
                  >
                    Upload Resume File
                  </button>
                </div>
              </div>

              {/* Upload Drag Box */}
              <div 
                onClick={() => fileInputRef.current.click()}
                className="glass-panel p-8 rounded-xl border-dashed border-2 border-white/10 hover:border-indigo-500/30 flex flex-col items-center justify-center cursor-pointer transition-all gap-3 bg-white/1"
              >
                <div className="p-4 bg-indigo-600/10 text-indigo-400 rounded-full">
                  <svg className="w-8 h-8" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
                    <path strokeLinecap="round" strokeLinejoin="round" d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" />
                  </svg>
                </div>
                <div className="text-center">
                  <h3 className="font-semibold text-gray-200">Select PDF or Word Document</h3>
                  <p className="text-xs text-gray-500 mt-1">Recommended files: PDF, DOCX (Max 10MB)</p>
                </div>
              </div>

              {/* Resumes List */}
              <div className="space-y-4">
                <h3 className="text-lg font-bold border-b border-white/5 pb-2">Uploaded Files</h3>
                {resumes.length > 0 ? (
                  resumes.map((res) => (
                    <div key={res.id} className="glass-panel p-6 rounded-xl flex items-center justify-between gap-6">
                      <div className="flex items-center gap-4 min-w-0">
                        <div className="w-10 h-10 bg-indigo-950/40 border border-indigo-500/20 text-indigo-400 rounded-lg flex items-center justify-center font-bold text-sm shrink-0">
                          {res.file_type.toUpperCase()}
                        </div>
                        <div className="min-w-0">
                          <div className="flex items-center gap-3">
                            <span className="font-semibold text-gray-200 text-sm truncate block">{res.file_name}</span>
                            {res.is_default && (
                              <span className="text-[10px] bg-emerald-950/40 text-emerald-400 border border-emerald-500/20 px-2 py-0.5 rounded font-semibold uppercase">
                                Default Active
                              </span>
                            )}
                          </div>
                          
                          <div className="flex flex-wrap gap-1 mt-2">
                            {(res.skills || []).slice(0, 10).map((skill, index) => (
                              <span key={index} className="text-[11px] bg-white/5 border border-white/5 text-gray-300 px-2 py-0.5 rounded">
                                {skill}
                              </span>
                            ))}
                          </div>
                        </div>
                      </div>

                      <div className="flex items-center gap-3 shrink-0">
                        <button
                          onClick={() => viewResumeDetails(res)}
                          className="text-xs text-gray-400 hover:text-gray-200 border border-white/10 hover:border-white/20 px-3 py-1.5 rounded transition-all"
                        >
                          Details
                        </button>
                        {!res.is_default && (
                          <button
                            onClick={() => setDefaultResume(res.id)}
                            className="text-xs text-gray-400 hover:text-gray-200 border border-white/10 hover:border-white/20 px-3 py-1.5 rounded transition-all"
                          >
                            Set Default
                          </button>
                        )}
                        <button
                          onClick={() => deleteResume(res.id)}
                          className="text-xs text-rose-400 hover:text-rose-300 border border-rose-500/10 hover:border-rose-500/30 px-3 py-1.5 rounded transition-all"
                        >
                          Delete
                        </button>
                      </div>
                    </div>
                  ))
                ) : (
                  <div className="glass-panel p-12 text-center text-gray-500 font-medium rounded-xl">
                    No resumes uploaded. Drag and drop a file above.
                  </div>
                )}
              </div>
            </div>
          )}

          {/* TAB: COVER LETTERS */}
          {activeTab === 'cover-letters' && <CoverLetters resumes={resumes} jobs={jobs} />}

          {/* TAB 5: SETTINGS */}
          {activeTab === 'settings' && (
            <div className="space-y-8 animate-fadeIn max-w-3xl">
              <div>
                <h2 className="text-2xl font-bold">Settings</h2>
                <p className="text-sm text-gray-400">Configure search parameters, thresholds, and LLM providers.</p>
              </div>

              <div className="glass-panel p-8 rounded-xl space-y-6">
                
                {/* Form fields */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  
                  <div>
                    <label className="text-xs font-semibold text-gray-400 uppercase tracking-wider block mb-2">
                      Minimum Match score (%)
                    </label>
                    <input
                      type="number"
                      value={settings.ats_min_score}
                      onChange={(e) => setSettings({ ...settings, ats_min_score: parseInt(e.target.value) || 0 })}
                      className="glass-input w-full px-4 py-2.5 rounded-lg text-sm text-gray-200"
                    />
                    <span className="text-[11px] text-gray-500 mt-1 block">Jobs scoring below this threshold will be filtered out automatically.</span>
                  </div>

                  <div>
                    <label className="text-xs font-semibold text-gray-400 uppercase tracking-wider block mb-2">
                      Scheduler Interval (minutes)
                    </label>
                    <input
                      type="number"
                      value={settings.scheduler_interval_minutes}
                      onChange={(e) => setSettings({ ...settings, scheduler_interval_minutes: parseInt(e.target.value) || 0 })}
                      className="glass-input w-full px-4 py-2.5 rounded-lg text-sm text-gray-200"
                    />
                    <span className="text-[11px] text-gray-500 mt-1 block">Frequency of running automated search and matching.</span>
                  </div>

                  <div className="md:col-span-2 flex items-center justify-between border-t border-white/5 pt-6">
                    <div>
                      <h4 className="font-semibold text-sm text-gray-200">Enable Auto-Submit</h4>
                      <p className="text-xs text-gray-500 mt-1">If enabled, the Playwright automation browser will submit applications automatically.</p>
                    </div>
                    <button
                      onClick={() => setSettings({ ...settings, auto_submit_enabled: !settings.auto_submit_enabled })}
                      className={`w-12 h-6 rounded-full p-1 transition-all ${settings.auto_submit_enabled ? 'bg-indigo-600 flex justify-end' : 'bg-white/10 flex justify-start'}`}
                    >
                      <span className="w-4 h-4 rounded-full bg-white shadow-md"></span>
                    </button>
                  </div>

                  <div className="md:col-span-2 flex items-center justify-between border-t border-white/5 pt-6">
                    <div>
                      <h4 className="font-semibold text-sm text-gray-200">Require Manual Review Pause</h4>
                      <p className="text-xs text-gray-500 mt-1">Pauses Playwright browser for 60 seconds before clicking the final submit button.</p>
                    </div>
                    <button
                      onClick={() => setSettings({ ...settings, require_manual_review: !settings.require_manual_review })}
                      className={`w-12 h-6 rounded-full p-1 transition-all ${settings.require_manual_review ? 'bg-indigo-600 flex justify-end' : 'bg-white/10 flex justify-start'}`}
                    >
                      <span className="w-4 h-4 rounded-full bg-white shadow-md"></span>
                    </button>
                  </div>

                </div>

                <div className="border-t border-white/5 pt-6 flex justify-end">
                  <button
                    onClick={() => showNotification("Settings saved (Simulated in development mode)", "success")}
                    className="glow-btn px-6 py-2.5 bg-gradient-to-r from-indigo-600 to-purple-600 text-white rounded-lg text-sm font-semibold shadow hover:shadow-indigo-600/20 transition-all"
                  >
                    Save Settings
                  </button>
                </div>
              </div>
            </div>
          )}

        </div>
      </main>

      {/* MODAL 1: JOB DETAILS */}
      {selectedJob && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="glass-panel w-full max-w-2xl rounded-2xl overflow-hidden shadow-2xl flex flex-col max-h-[85vh]">
            <div className="p-6 border-b border-white/5 flex justify-between items-center">
              <div>
                <h3 className="text-lg font-bold text-gray-200">{selectedJob.title}</h3>
                <p className="text-xs text-gray-400 mt-0.5">{selectedJob.company_name || "Unknown Company"}</p>
              </div>
              <button 
                onClick={() => setSelectedJob(null)}
                className="text-gray-400 hover:text-gray-200 text-sm font-medium border border-white/10 px-3 py-1 rounded-md"
              >
                Close
              </button>
            </div>
            
            <div className="p-6 overflow-y-auto space-y-6 text-sm">
              <div className="grid grid-cols-2 gap-4 bg-white/2 p-4 rounded-xl border border-white/5">
                <div>
                  <span className="text-xs text-gray-500 block">Location</span>
                  <span className="font-medium text-gray-300">{selectedJob.location || "Remote"}</span>
                </div>
                <div>
                  <span className="text-xs text-gray-500 block">Job Source</span>
                  <span className="font-medium text-gray-300 capitalize">{selectedJob.source}</span>
                </div>
                <div>
                  <span className="text-xs text-gray-500 block">External ID</span>
                  <span className="font-medium text-gray-300 truncate block">{selectedJob.external_id}</span>
                </div>
                <div>
                  <span className="text-xs text-gray-500 block">Posting URL</span>
                  <a href={selectedJob.url} target="_blank" rel="noopener noreferrer" className="text-indigo-400 hover:underline truncate block">
                    Link to original
                  </a>
                </div>
              </div>

              {selectedJob.ats_score !== null && selectedJob.ats_score !== undefined && (
                <div className="space-y-3">
                  <h4 className="font-bold text-gray-200">ATS Match Scoring</h4>
                  <div className="grid grid-cols-3 gap-3">
                    <div className="bg-white/2 p-3 rounded-lg border border-white/5 text-center">
                      <span className="text-xs text-gray-400 block mb-1">Overall</span>
                      <span className="font-bold text-base text-gray-200">{selectedJob.ats_score}%</span>
                    </div>
                    <div className="bg-white/2 p-3 rounded-lg border border-white/5 text-center">
                      <span className="text-xs text-gray-400 block mb-1">Keyword</span>
                      <span className="font-bold text-base text-gray-200">{selectedJob.keyword_score ?? '—'}%</span>
                    </div>
                    <div className="bg-white/2 p-3 rounded-lg border border-white/5 text-center">
                      <span className="text-xs text-gray-400 block mb-1">Skill Match</span>
                      <span className="font-bold text-base text-gray-200">{selectedJob.skill_score}%</span>
                    </div>
                    <div className="bg-white/2 p-3 rounded-lg border border-white/5 text-center">
                      <span className="text-xs text-gray-400 block mb-1">Experience</span>
                      <span className="font-bold text-base text-gray-200">{selectedJob.experience_score}%</span>
                    </div>
                    <div className="bg-white/2 p-3 rounded-lg border border-white/5 text-center">
                      <span className="text-xs text-gray-400 block mb-1">Education</span>
                      <span className="font-bold text-base text-gray-200">{selectedJob.education_score ?? '—'}%</span>
                    </div>
                    <div className="bg-white/2 p-3 rounded-lg border border-white/5 text-center">
                      <span className="text-xs text-gray-400 block mb-1">Status</span>
                      <span className="font-bold text-base text-gray-200">{selectedJob.ats_status ?? '—'}</span>
                    </div>
                  </div>

                  {selectedJob.match_details && (
                    <div className="space-y-3 text-sm">
                      {selectedJob.match_details.reasons?.length > 0 && (
                        <div>
                          <p className="font-semibold text-gray-200">Why this matches</p>
                          <ul className="list-disc pl-5 text-gray-400">
                            {selectedJob.match_details.reasons.map((r, i) => (
                              <li key={i}>{r}</li>
                            ))}
                          </ul>
                        </div>
                      )}
                      {selectedJob.match_details.missing_skills?.length > 0 && (
                        <div>
                          <p className="font-semibold text-amber-300">Missing skills</p>
                          <div className="flex flex-wrap gap-1 mt-1">
                            {selectedJob.match_details.missing_skills.map((s, i) => (
                              <span key={i} className="bg-amber-500/20 text-amber-300 text-xs px-2 py-0.5 rounded">
                                {s}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}
                      {selectedJob.match_details.suggestions?.length > 0 && (
                        <div>
                          <p className="font-semibold text-gray-200">Suggestions</p>
                          <ul className="list-disc pl-5 text-gray-400">
                            {selectedJob.match_details.suggestions.map((s, i) => (
                              <li key={i}>{s}</li>
                            ))}
                          </ul>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )}

              {selectedJob.description && (
                <div className="space-y-2">
                  <h4 className="font-bold text-gray-200">Job Description</h4>
                  <div className="bg-white/2 p-4 rounded-xl border border-white/5 text-gray-400 text-xs leading-relaxed max-h-48 overflow-y-auto whitespace-pre-wrap">
                    {selectedJob.description}
                  </div>
                </div>
              )}

              {selectedJob.requirements && (
                <div className="space-y-2">
                  <h4 className="font-bold text-gray-200">Job Requirements</h4>
                  <div className="bg-white/2 p-4 rounded-xl border border-white/5 text-gray-400 text-xs leading-relaxed max-h-48 overflow-y-auto whitespace-pre-wrap">
                    {selectedJob.requirements}
                  </div>
                </div>
              )}
            </div>

            <div className="p-4 border-t border-white/5 bg-white/1 flex justify-end gap-3">
              <button
                onClick={() => setSelectedJob(null)}
                className="text-xs text-gray-400 hover:text-gray-200 border border-white/10 px-4 py-2 rounded-lg"
              >
                Cancel
              </button>
              {selectedJob.status === 'discovered' && (
                <button
                  onClick={() => {
                    prepareApplication(selectedJob.id);
                    setSelectedJob(null);
                  }}
                  className="text-xs bg-indigo-600 hover:bg-indigo-700 text-white font-medium px-4 py-2 rounded-lg"
                >
                  Tailor & Apply
                </button>
              )}
            </div>
          </div>
        </div>
      )}

      {/* MODAL 2: APPLICATION REVIEW */}
      {selectedApp && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="glass-panel w-full max-w-3xl rounded-2xl overflow-hidden shadow-2xl flex flex-col max-h-[90vh]">
            <div className="p-6 border-b border-white/5 flex justify-between items-center bg-black/20">
              <div>
                <h3 className="text-lg font-bold text-gray-200">Tailored Assets Review</h3>
                <span className="text-xs text-gray-400 capitalize">Application Status: {selectedApp.status}</span>
              </div>
              <button 
                onClick={() => setSelectedApp(null)}
                className="text-gray-400 hover:text-gray-200 text-sm font-medium border border-white/10 px-3 py-1 rounded-md"
              >
                Close
              </button>
            </div>
            
            <div className="p-6 overflow-y-auto space-y-6 text-sm">
              
              {/* Cover Letter Text */}
              <div className="space-y-2">
                <h4 className="font-bold text-gray-200 flex justify-between items-center">
                  <span>Cover Letter Content</span>
                  {selectedApp.cover_letter_path && (
                    <span className="text-[10px] text-gray-500 font-normal">Path: {selectedApp.cover_letter_path}</span>
                  )}
                </h4>
                <div className="bg-white/2 p-4 rounded-xl border border-white/5 text-gray-400 text-xs leading-relaxed max-h-60 overflow-y-auto whitespace-pre-wrap">
                  {selectedApp.cover_letter_text || "No tailored cover letter generated."}
                </div>
              </div>

              {/* Tailored Resume Path info */}
              {selectedApp.tailored_resume_path && (
                <div className="space-y-2">
                  <h4 className="font-bold text-gray-200">Tailored Resume</h4>
                  <div className="bg-white/2 p-4 rounded-xl border border-white/5 flex items-center justify-between text-xs">
                    <span className="text-gray-400 font-medium">Tailored file stored on server:</span>
                    <code className="text-indigo-400">{selectedApp.tailored_resume_path}</code>
                  </div>
                </div>
              )}

              {/* Form submit review logs */}
              {selectedApp.status === 'failed' && (
                <div className="bg-rose-950/20 border border-rose-500/20 p-4 rounded-xl">
                  <h4 className="font-bold text-rose-400 text-sm">Submission Failure</h4>
                  <p className="text-xs text-rose-300 mt-1 leading-relaxed">
                    Playwright submission crashed or failed to find form fields. Ensure the job page URL is accessible.
                  </p>
                </div>
              )}
            </div>

            <div className="p-4 border-t border-white/5 bg-white/1 flex justify-end gap-3">
              <button
                onClick={() => setSelectedApp(null)}
                className="text-xs text-gray-400 hover:text-gray-200 border border-white/10 px-4 py-2 rounded-lg"
              >
                Close
              </button>
              {selectedApp.status === 'ready' && (
                <button
                  onClick={() => {
                    submitApplication(selectedApp.id);
                    setSelectedApp(null);
                  }}
                  className="text-xs bg-indigo-600 hover:bg-indigo-700 text-white font-medium px-4 py-2 rounded-lg"
                >
                  Submit Application
                </button>
              )}
            </div>
          </div>
        </div>
      )}

      {/* MODAL 3: RESUME DETAILS */}
      {selectedResume && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="glass-panel w-full max-w-3xl rounded-2xl overflow-hidden shadow-2xl flex flex-col max-h-[90vh]">
            <div className="p-6 border-b border-white/5 flex justify-between items-center bg-black/20">
              <div>
                <h3 className="text-lg font-bold text-gray-200">Resume Details</h3>
                <span className="text-xs text-gray-400">{selectedResume.title} ({selectedResume.file_type?.toUpperCase()})</span>
              </div>
              <button 
                onClick={() => setSelectedResume(null)}
                className="text-gray-400 hover:text-gray-200 text-sm font-medium border border-white/10 px-3 py-1 rounded-md"
              >
                Close
              </button>
            </div>
            
            <div className="p-6 overflow-y-auto space-y-6 text-sm">
              
              {/* Meta Info */}
              <div className="grid grid-cols-2 gap-4 bg-white/2 p-4 rounded-xl border border-white/5">
                <div>
                  <span className="text-xs text-gray-500 block">File Name</span>
                  <span className="font-medium text-gray-300">{selectedResume.file_name || "N/A"}</span>
                </div>
                <div>
                  <span className="text-xs text-gray-500 block">File Size</span>
                  <span className="font-medium text-gray-300">{selectedResume.file_size ? `${(selectedResume.file_size / 1024).toFixed(1)} KB` : "N/A"}</span>
                </div>
                <div>
                  <span className="text-xs text-gray-500 block">Uploaded At</span>
                  <span className="font-medium text-gray-300">{selectedResume.created_at ? new Date(selectedResume.created_at).toLocaleString() : "N/A"}</span>
                </div>
                <div>
                  <span className="text-xs text-gray-500 block">Default</span>
                  <span className="font-medium text-gray-300">{selectedResume.is_default ? "Yes" : "No"}</span>
                </div>
              </div>

              {/* Extracted Skills */}
              <div className="space-y-2">
                <h4 className="font-bold text-gray-200">Extracted Skills</h4>
                <div className="flex flex-wrap gap-1.5">
                  {(selectedResume.skills || []).length > 0 ? (
                    selectedResume.skills.map((skill, index) => (
                      <span key={index} className="text-xs bg-indigo-950/40 border border-indigo-800/30 text-indigo-300 px-2 py-0.5 rounded-md font-medium">
                        {skill}
                      </span>
                    ))
                  ) : (
                    <span className="text-xs text-gray-500">No skills extracted</span>
                  )}
                </div>
              </div>

              {/* Experience */}
              <div className="space-y-2">
                <h4 className="font-bold text-gray-200">Experience</h4>
                <div className="bg-white/2 p-4 rounded-xl border border-white/5 text-gray-400 text-xs leading-relaxed max-h-48 overflow-y-auto whitespace-pre-wrap">
                  {selectedResume.experience && selectedResume.experience.length > 0 
                    ? JSON.stringify(selectedResume.experience, null, 2)
                    : "No experience extracted"}
                </div>
              </div>

              {/* Education */}
              <div className="space-y-2">
                <h4 className="font-bold text-gray-200">Education</h4>
                <div className="bg-white/2 p-4 rounded-xl border border-white/5 text-gray-400 text-xs leading-relaxed max-h-48 overflow-y-auto whitespace-pre-wrap">
                  {selectedResume.education && selectedResume.education.length > 0 
                    ? JSON.stringify(selectedResume.education, null, 2)
                    : "No education extracted"}
                </div>
              </div>

              {/* Projects */}
              <div className="space-y-2">
                <h4 className="font-bold text-gray-200">Projects</h4>
                <div className="bg-white/2 p-4 rounded-xl border border-white/5 text-gray-400 text-xs leading-relaxed max-h-48 overflow-y-auto whitespace-pre-wrap">
                  {selectedResume.projects && selectedResume.projects.length > 0 
                    ? JSON.stringify(selectedResume.projects, null, 2)
                    : "No projects extracted"}
                </div>
              </div>

              {/* Certifications */}
              <div className="space-y-2">
                <h4 className="font-bold text-gray-200">Certifications</h4>
                <div className="flex flex-wrap gap-1.5">
                  {(selectedResume.certifications || []).length > 0 ? (
                    selectedResume.certifications.map((cert, index) => (
                      <span key={index} className="text-xs bg-emerald-950/40 border border-emerald-800/30 text-emerald-300 px-2 py-0.5 rounded-md font-medium">
                        {cert}
                      </span>
                    ))
                  ) : (
                    <span className="text-xs text-gray-500">No certifications extracted</span>
                  )}
                </div>
              </div>

              {/* Versions */}
              <div className="space-y-2">
                <div className="flex justify-between items-center">
                  <h4 className="font-bold text-gray-200">Version History</h4>
                  <div className="flex gap-2">
                    <button
                      onClick={() => generateResumeVersion(selectedResume.id)}
                      className="text-xs bg-indigo-600 hover:bg-indigo-700 text-white font-medium px-3 py-1.5 rounded transition-all"
                    >
                      Generate New Version
                    </button>
                    {jobs.length > 0 && (
                      <select
                        id="tailor-job-select"
                        className="text-xs bg-white/5 border border-white/10 text-gray-300 rounded px-2 py-1.5"
                        defaultValue=""
                      >
                        <option value="" disabled>Tailor for Job...</option>
                        {jobs.map((job) => (
                          <option key={job.id} value={job.id}>{job.title} at {job.company_name || 'Unknown'}</option>
                        ))}
                      </select>
                    )}
                    <button
                      onClick={() => {
                        const selectEl = document.getElementById('tailor-job-select');
                        const jobId = selectEl ? parseInt(selectEl.value) : null;
                        if (!jobId) {
                          showNotification("Please select a job to tailor for.", "error");
                          return;
                        }
                        tailorResume(selectedResume.id, jobId);
                      }}
                      className="text-xs bg-gradient-to-r from-emerald-600 to-teal-600 hover:from-emerald-700 hover:to-teal-700 text-white font-medium px-3 py-1.5 rounded transition-all"
                    >
                      Tailor Resume
                    </button>
                  </div>
                </div>
                {resumeVersions.length > 0 ? (
                  <div className="space-y-2">
                    {resumeVersions.map((ver) => (
                      <div key={ver.id} className="bg-white/2 p-3 rounded-lg border border-white/5 flex justify-between items-center gap-3">
                        <div className="min-w-0">
                          <span className="text-xs font-semibold text-gray-300">Version {ver.version_num}</span>
                          {ver.job_id && <span className="text-[10px] text-indigo-400 ml-2">Job #{ver.job_id}</span>}
                          <span className="text-[10px] text-gray-500 block">{new Date(ver.created_at).toLocaleString()}</span>
                        </div>
                        <div className="flex items-center gap-2 shrink-0">
                          {ver.original_content && (
                            <button
                              onClick={() => setSelectedVersion(ver)}
                              className="text-xs text-emerald-400 hover:text-emerald-300 border border-emerald-500/20 hover:border-emerald-500/40 px-2 py-1 rounded transition-all"
                            >
                              Diff
                            </button>
                          )}
                          <button
                            onClick={() => previewResume(ver.id)}
                            className="text-xs text-gray-400 hover:text-gray-200 border border-white/10 hover:border-white/20 px-2 py-1 rounded transition-all"
                          >
                            Preview
                          </button>
                          <button
                            onClick={() => downloadResume(ver.id, "pdf")}
                            className="text-xs text-indigo-400 hover:text-indigo-300 border border-indigo-500/20 hover:border-indigo-500/40 px-2 py-1 rounded transition-all"
                          >
                            PDF
                          </button>
                          <button
                            onClick={() => downloadResume(ver.id, "tex")}
                            className="text-xs text-purple-400 hover:text-purple-300 border border-purple-500/20 hover:border-purple-500/40 px-2 py-1 rounded transition-all"
                          >
                            TEX
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <span className="text-xs text-gray-500">No versions available. Generate one above.</span>
                )}
              </div>

            </div>

            <div className="p-4 border-t border-white/5 bg-white/1 flex justify-end gap-3">
              <button
                onClick={() => setSelectedResume(null)}
                className="text-xs text-gray-400 hover:text-gray-200 border border-white/10 px-4 py-2 rounded-lg"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL 3: DIFF VIEWER */}
      {selectedVersion && (
        <DiffViewer
          version={selectedVersion}
          onClose={() => setSelectedVersion(null)}
        />
      )}
    </div>
  );
}
