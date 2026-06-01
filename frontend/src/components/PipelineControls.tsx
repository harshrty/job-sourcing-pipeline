import { KeyboardEvent, useEffect, useState } from 'react';
import { Loader2, Play, Search, Settings, Zap } from 'lucide-react';
import { useDiscover, useDiscoveryStatus, useTriggerPipeline, LEADS_KEY } from '../api/queries';
import { usePipelineStore } from '../store/usePipelineStore';
import { useSettingsStore } from '../store/useSettingsStore';
import { useQueryClient } from '@tanstack/react-query';

export const PipelineControls = () => {
  const [url, setUrl] = useState('');
  const [discovering, setDiscovering] = useState(false);
  const qc = useQueryClient();

  const { mutateAsync: trigger, isPending } = useTriggerPipeline();
  const { mutateAsync: startDiscover } = useDiscover();
  const { data: discStatus } = useDiscoveryStatus(discovering);
  const { setRunning, addLog, clearLogs } = usePipelineStore();
  const { openSettings } = useSettingsStore();

  // Watch for discovery completion
  useEffect(() => {
    if (discovering && discStatus && !discStatus.running && discStatus.finished_at) {
      setDiscovering(false);
      qc.invalidateQueries({ queryKey: LEADS_KEY });
    }
  }, [discovering, discStatus, qc]);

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
          ? '✓ Lead evaluated and saved to pipeline.'
          : `✗ Rejected: ${result.rejection_reason || 'Not a match.'}`,
      );
    } catch (err: unknown) {
      addLog(`ERROR: ${err instanceof Error ? err.message : String(err)}`);
    } finally {
      setRunning(false);
    }
  };

  const discover = async () => {
    if (discovering || isPending) return;
    try {
      await startDiscover();
      setDiscovering(true);
    } catch (err: unknown) {
      console.error('Discover failed to start:', err);
    }
  };

  const onKey = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter') run();
  };

  const discoverLabel = () => {
    if (!discovering) return 'Discover Jobs';
    if (!discStatus) return 'Scanning…';
    const { found, processed, new: newCount } = discStatus;
    if (found === 0) return 'Scanning platforms…';
    return `${processed}/${newCount} processed · ${discStatus.matched} matched`;
  };

  return (
    <header className="sticky top-0 z-50 border-b border-gray-700/60 bg-gray-900/95 backdrop-blur">
      <div className="mx-auto flex max-w-7xl flex-col gap-2 px-6 py-4">
        {/* Row 1: brand + URL input + trigger */}
        <div className="flex items-center gap-3">
          <div className="mr-2 flex flex-shrink-0 items-center gap-2">
            <Zap className="h-5 w-5 text-blue-400" />
            <span className="text-sm font-bold tracking-tight text-white">JobPipeline</span>
          </div>

          <input
            type="url"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            onKeyDown={onKey}
            placeholder="Paste job posting URL and press Enter…"
            className="flex-1 rounded-lg border border-gray-600 bg-gray-800 px-4 py-2.5 text-sm text-white placeholder-gray-500 transition focus:border-transparent focus:outline-none focus:ring-2 focus:ring-blue-500"
          />

          <button
            onClick={run}
            disabled={isPending || !url.trim()}
            className="flex flex-shrink-0 items-center gap-2 rounded-lg bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-blue-500 disabled:cursor-not-allowed disabled:bg-gray-700 disabled:text-gray-500"
          >
            {isPending ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Play className="h-4 w-4 fill-current" />
            )}
            {isPending ? 'Running…' : 'Trigger Pipeline'}
          </button>

          {/* Discover Jobs button */}
          <button
            onClick={discover}
            disabled={discovering || isPending}
            className="flex flex-shrink-0 items-center gap-2 rounded-lg bg-emerald-600 px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-emerald-500 disabled:cursor-not-allowed disabled:bg-gray-700 disabled:text-gray-500"
          >
            {discovering ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Search className="h-4 w-4" />
            )}
            {discoverLabel()}
          </button>

          {/* Settings gear */}
          <button
            onClick={openSettings}
            className="flex-shrink-0 rounded-lg border border-gray-600 p-2.5 text-gray-400 transition-colors hover:border-gray-500 hover:text-white"
            aria-label="Open settings"
          >
            <Settings className="h-4 w-4" />
          </button>
        </div>

        {/* Row 2: discovery progress bar (only while running) */}
        {discovering && discStatus && discStatus.new > 0 && (
          <div className="flex items-center gap-3 text-xs text-gray-400">
            <span className="whitespace-nowrap">
              LinkedIn · Naukri · Wellfound · RemoteOK · YC · Adzuna
            </span>
            <div className="relative flex-1 overflow-hidden rounded-full bg-gray-700 h-1.5">
              <div
                className="h-full rounded-full bg-emerald-500 transition-all duration-500"
                style={{ width: `${Math.round((discStatus.processed / discStatus.new) * 100)}%` }}
              />
            </div>
            <span className="whitespace-nowrap">
              {discStatus.found} found · {discStatus.new} new · {discStatus.matched} matched
            </span>
          </div>
        )}
      </div>
    </header>
  );
};
