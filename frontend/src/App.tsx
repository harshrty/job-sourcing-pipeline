import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { Dashboard } from './components/Dashboard';
import { LogViewer } from './components/LogViewer';
import { PipelineControls } from './components/PipelineControls';
import { SettingsModal } from './components/SettingsModal';
import { ToastContainer } from './components/ToastContainer';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { retry: 1, staleTime: 4_000 },
  },
});

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <div className="min-h-screen bg-[#050810] text-white grid-bg">
        {/* Ambient glow blobs */}
        <div className="pointer-events-none fixed inset-0 overflow-hidden">
          <div className="absolute -top-40 -left-40 h-96 w-96 rounded-full bg-blue-600/10 blur-3xl" />
          <div className="absolute top-1/3 -right-40 h-96 w-96 rounded-full bg-violet-600/10 blur-3xl" />
          <div className="absolute bottom-0 left-1/3 h-64 w-64 rounded-full bg-emerald-600/8 blur-3xl" />
        </div>

        <PipelineControls />
        <SettingsModal />
        <ToastContainer />

        <main className="relative mx-auto max-w-7xl px-6 py-8">
          <LogViewer />

          <div className="mb-8">
            <h1 className="text-3xl font-extrabold tracking-tight gradient-text">
              Outreach Pipeline
            </h1>
            <p className="mt-1.5 text-sm text-slate-400">
              Autonomous job sourcing · AI gatekeeper · personalised DM generation
            </p>
          </div>

          <Dashboard />
        </main>
      </div>
    </QueryClientProvider>
  );
}
