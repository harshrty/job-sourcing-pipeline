import { Terminal, X } from 'lucide-react';
import { usePipelineStore } from '../store/usePipelineStore';

function colorLine(line: string): string {
  const l = line.toLowerCase();
  if (l.includes('error') || l.includes('failed') || l.includes('blocked') || l.includes('rejected')) return 'text-red-400';
  if (l.includes('match') || l.includes('saved') || l.includes('ok') || l.includes('✓')) return 'text-emerald-400';
  if (l.includes('warn') || l.includes('timeout') || l.includes('weak')) return 'text-amber-400';
  if (l.includes('gatekeeper') || l.includes('strategist') || l.includes('copywriter')) return 'text-violet-400';
  if (l.includes('scraping') || l.includes('linkedin') || l.includes('naukri') || l.includes('wellfound')) return 'text-cyan-400';
  if (l.includes('discovery') || l.includes('scanning') || l.includes('found')) return 'text-blue-400';
  return 'text-slate-400';
}

export const LogViewer = () => {
  const { activeLogs, clearLogs } = usePipelineStore();

  if (activeLogs.length === 0) return null;

  return (
    <div className="mb-8 overflow-hidden rounded-2xl border border-white/8 bg-black/60 backdrop-blur-sm">
      {/* Terminal header */}
      <div className="flex items-center justify-between border-b border-white/8 bg-black/40 px-4 py-2.5">
        <div className="flex items-center gap-3">
          {/* macOS-style dots */}
          <div className="flex gap-1.5">
            <span className="h-3 w-3 rounded-full bg-red-500/70" />
            <span className="h-3 w-3 rounded-full bg-amber-500/70" />
            <span className="h-3 w-3 rounded-full bg-emerald-500/70" />
          </div>
          <div className="flex items-center gap-1.5">
            <Terminal className="h-3.5 w-3.5 text-slate-500" />
            <span className="text-[11px] font-semibold uppercase tracking-widest text-slate-500">
              Pipeline Log
            </span>
          </div>
        </div>
        <button
          onClick={clearLogs}
          className="rounded-md p-1 text-slate-600 transition-colors hover:bg-white/5 hover:text-slate-400"
          aria-label="Clear logs"
        >
          <X className="h-3.5 w-3.5" />
        </button>
      </div>

      {/* Log lines */}
      <div className="max-h-52 overflow-y-auto p-4 font-mono text-xs space-y-0.5">
        {activeLogs.map((line, i) => {
          const cls = colorLine(line);
          return (
            <div key={i} className={`flex gap-2 leading-relaxed whitespace-pre-wrap ${cls}`}>
              <span className="select-none text-slate-700">{String(i + 1).padStart(3, '0')}</span>
              <span>{line}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
};
