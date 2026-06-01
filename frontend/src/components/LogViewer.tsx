import { Terminal, X } from 'lucide-react';
import { usePipelineStore } from '../store/usePipelineStore';

export const LogViewer = () => {
  const { activeLogs, clearLogs } = usePipelineStore();

  if (activeLogs.length === 0) return null;

  return (
    <div className="mb-6 rounded-xl border border-gray-700 bg-gray-900 overflow-hidden">
      <div className="flex items-center justify-between border-b border-gray-700 px-4 py-2">
        <div className="flex items-center gap-2">
          <Terminal className="h-4 w-4 text-green-400" />
          <span className="text-xs font-semibold uppercase tracking-widest text-green-400">
            Pipeline Log
          </span>
        </div>
        <button
          onClick={clearLogs}
          className="text-gray-500 transition-colors hover:text-gray-300"
          aria-label="Clear logs"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className="max-h-52 overflow-y-auto p-4 font-mono text-xs text-green-300 space-y-0.5">
        {activeLogs.map((line, i) => (
          <div key={i} className="whitespace-pre-wrap leading-relaxed">
            {line}
          </div>
        ))}
      </div>
    </div>
  );
};
