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
      <div className="min-h-screen bg-gray-950 text-white">
        <PipelineControls />
        <SettingsModal />
        <ToastContainer />

        <main className="mx-auto max-w-7xl px-6 py-8">
          <LogViewer />

          <div className="mb-6">
            <h1 className="text-2xl font-bold text-white">Outreach Pipeline</h1>
            <p className="mt-1 text-sm text-gray-400">
              Autonomous job sourcing · AI gatekeeper · DM generation
            </p>
          </div>

          <Dashboard />
        </main>
      </div>
    </QueryClientProvider>
  );
}
