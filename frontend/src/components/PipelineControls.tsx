import { KeyboardEvent, useEffect, useRef, useState } from 'react';
import { Loader2, Play, Search, Settings, Sparkles } from 'lucide-react';
import { useDiscover, useDiscoveryStatus, useTriggerPipeline, LEADS_KEY } from '../api/queries';
import { usePipelineStore } from '../store/usePipelineStore';
import { useSettingsStore } from '../store/useSettingsStore';
import { useToast } from '../hooks/useToast';
import { useQueryClient } from '@tanstack/react-query';

export const PipelineControls = () => {
  const [url, setUrl] = useState('');
  const [discovering, setDiscovering] = useState(false);
  const qc = useQueryClient();
  const toast = useToast();
  const prevLogCountRef = useRef(0);

  const { mutateAsync: trigger, isPending } = useTriggerPipeline();
  const { mutateAsync: startDiscover } = useDiscover();
  const { data: discStatus } = useDiscoveryStatus(discovering);
  const { setRunning, addLog, clearLogs } = usePipelineStore();
  const { openSettings } = useSettingsStore();

  useEffect(() => {
    if (discovering && discStatus && !discStatus.running && discStatus.finished_at) {
      setDiscovering(false);
      prevLogCountRef.current = 0;
      qc.invalidateQueries({ queryKey: LEADS_KEY });
    }
  }, [discovering, discStatus, qc]);

  useEffect(() => {
    if (discovering && discStatus?.logs) {
      const newLines = discStatus.logs.slice(prevLogCountRef.current);
      newLines.forEach(addLog);
      prevLogCountRef.current = discStatus.logs.length;
    }
    if (!discovering) prevLogCountRef.current = 0;
  }, [discStatus?.logs, discovering, addLog]);

  const run = async () => {
    const trimmed = url.trim();
    if (!trimmed || isPending) return;
    clearLogs();
    setRunning(true);
    addLog('Pipeline triggered — awaiting scrape…');
    try {
      const result = await trigger(trimmed);
      result.logs?.forEach((l: string) => addLog(l));
      addLog(
        result.is_match
          ? `✓ Match! Score ${result.match_score}/10 (${result.match_verdict}) — lead saved.`
          : `✗ Rejected: ${result.rejection_reason || 'Not a match.'}`,
      );
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : String(err);
      addLog(`ERROR: ${msg}`);
      toast(`Pipeline failed: ${msg}`);
    } finally {
      setRunning(false);
    }
  };

  const discover = async () => {
    if (discovering || isPending) return;
    try {
      clearLogs();
      await startDiscover();
      setDiscovering(true);
      addLog('Discovery started — scanning 8 platforms…');
    } catch (err: unknown) {
      toast(`Discovery failed to start: ${err instanceof Error ? err.message : String(err)}`);
    }
  };

  const onKey = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter') run();
  };

  const pct =
    discStatus && discStatus.new > 0
      ? Math.round((discStatus.processed / discStatus.new) * 100)
      : 0;

  const discoverLabel = () => {
    if (!discovering) return 'Discover Jobs';
    if (!discStatus || discStatus.found === 0) return 'Scanning…';
    return `${discStatus.processed}/${discStatus.new} · ${discStatus.matched} matched`;
  };

  return (
    <header className="sticky top-0 z-50 border-b border-white/5 bg-[#050810]/90 backdrop-blur-xl">
      {/* Gradient accent line at top */}
      <div className="h-[2px] w-full bg-gradient-to-r from-blue-600 via-violet-500 to-cyan-400" />

      <div className="mx-auto flex max-w-7xl flex-col gap-2.5 px-6 py-3.5">
        {/* Row 1 */}
        <div className="flex items-center gap-3">
          {/* Brand */}
          <div className="mr-1 flex flex-shrink-0 items-center gap-2">
            <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-gradient-to-br from-blue-500 to-violet-600 shadow-lg shadow-blue-500/30">
              <Sparkles className="h-3.5 w-3.5 text-white" />
            </div>
            <span className="text-sm font-bold tracking-tight gradient-text">JobPipeline</span>
          </div>

          {/* URL input */}
          <div className="relative flex-1">
            <input
              type="url"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              onKeyDown={onKey}
              placeholder="Paste a job posting URL and press Enter…"
              className="w-full rounded-xl border border-white/10 bg-white/5 px-4 py-2.5 text-sm text-white placeholder-slate-500 backdrop-blur transition-all focus:border-blue-500/60 focus:bg-white/8 focus:outline-none focus:ring-2 focus:ring-blue-500/30"
            />
          </div>

          {/* Trigger button */}
          <button
            onClick={run}
            disabled={isPending || !url.trim()}
            className="flex flex-shrink-0 items-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 px-5 py-2.5 text-sm font-semibold text-white shadow-lg shadow-blue-500/20 transition-all hover:from-blue-500 hover:to-violet-500 hover:shadow-blue-500/30 disabled:cursor-not-allowed disabled:from-gray-700 disabled:to-gray-700 disabled:shadow-none disabled:text-gray-500"
          >
            {isPending ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Play className="h-4 w-4 fill-current" />
            )}
            {isPending ? 'Running…' : 'Run Pipeline'}
          </button>

          {/* Discover button */}
          <button
            onClick={discover}
            disabled={discovering || isPending}
            className={`flex flex-shrink-0 items-center gap-2 rounded-xl px-5 py-2.5 text-sm font-semibold text-white shadow-lg transition-all disabled:cursor-not-allowed disabled:from-gray-700 disabled:to-gray-700 disabled:shadow-none disabled:text-gray-500 ${
              discovering
                ? 'bg-gradient-to-r from-emerald-700 to-teal-700 shadow-emerald-500/20 animate-pulse-slow'
                : 'bg-gradient-to-r from-emerald-600 to-teal-500 shadow-emerald-500/20 hover:from-emerald-500 hover:to-teal-400 hover:shadow-emerald-500/30'
            }`}
          >
            {discovering ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Search className="h-4 w-4" />
            )}
            {discoverLabel()}
          </button>

          {/* Settings */}
          <button
            onClick={openSettings}
            className="flex-shrink-0 rounded-xl border border-white/10 bg-white/5 p-2.5 text-slate-400 backdrop-blur transition-all hover:border-white/20 hover:bg-white/10 hover:text-white"
            aria-label="Open settings"
          >
            <Settings className="h-4 w-4" />
          </button>
        </div>

        {/* Row 2: discovery progress */}
        {discovering && discStatus && (
          <div className="flex items-center gap-3 rounded-lg border border-emerald-500/20 bg-emerald-500/5 px-3 py-1.5 text-xs text-emerald-300/80">
            <span className="whitespace-nowrap font-medium text-emerald-400">Scanning</span>
            <span className="hidden whitespace-nowrap text-emerald-300/50 sm:inline">
              LinkedIn · Naukri · Wellfound · RemoteOK · YC · Adzuna · Indeed · Internshala
            </span>
            <div className="relative flex-1 overflow-hidden rounded-full bg-emerald-900/40 h-1.5">
              <div
                className="h-full rounded-full bg-gradient-to-r from-emerald-400 to-teal-300 transition-all duration-700"
                style={{ width: `${Math.max(pct, 3)}%` }}
              />
            </div>
            <span className="whitespace-nowrap tabular-nums">
              {discStatus.new > 0
                ? `${discStatus.found} found · ${discStatus.new} new · ${discStatus.matched} matched`
                : 'Initialising…'}
            </span>
          </div>
        )}
      </div>
    </header>
  );
};
