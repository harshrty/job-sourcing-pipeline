import { useState } from 'react';
import { Inbox, Loader2, Search, SlidersHorizontal, X } from 'lucide-react';
import { LeadFilters, useLeads } from '../api/queries';
import { LeadCard } from './LeadCard';

const STATUS_FILTERS = [
  { value: '',               label: 'All',          cls: 'border-white/10 text-slate-400 hover:border-white/20 hover:text-white' },
  { value: 'Awaiting Review',label: 'Strong',        cls: 'border-violet-500/30 text-violet-300 hover:border-violet-400/50 data-[active=true]:bg-violet-500/15 data-[active=true]:border-violet-500/50 data-[active=true]:text-violet-200' },
  { value: 'Good Match',     label: 'Good',          cls: 'border-blue-500/30 text-blue-300 hover:border-blue-400/50 data-[active=true]:bg-blue-500/15 data-[active=true]:border-blue-500/50 data-[active=true]:text-blue-200' },
  { value: 'Weak Match',     label: 'Weak',          cls: 'border-amber-500/30 text-amber-300 hover:border-amber-400/50 data-[active=true]:bg-amber-500/15 data-[active=true]:border-amber-500/50 data-[active=true]:text-amber-200' },
  { value: 'Approved',       label: 'Approved',      cls: 'border-green-500/30 text-green-300 hover:border-green-400/50 data-[active=true]:bg-green-500/15 data-[active=true]:border-green-500/50 data-[active=true]:text-green-200' },
];

export const Dashboard = () => {
  const [statusFilter, setStatusFilter] = useState('');
  const [companyFilter, setCompanyFilter] = useState('');
  const [showSearch, setShowSearch] = useState(false);

  const filters: LeadFilters = {
    status: statusFilter || undefined,
    company: companyFilter || undefined,
  };

  const { data, isLoading, error } = useLeads(filters);
  const leads = data?.leads ?? [];
  const total = data?.total ?? 0;

  if (isLoading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <div className="flex flex-col items-center gap-3">
          <Loader2 className="h-8 w-8 animate-spin text-violet-400" />
          <p className="text-sm text-slate-500">Loading leads…</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex h-64 items-center justify-center">
        <div className="rounded-2xl border border-red-500/20 bg-red-500/5 px-6 py-4 text-sm text-red-400">
          Failed to load leads — is the backend running on port 8000?
        </div>
      </div>
    );
  }

  const hasFilters = statusFilter || companyFilter;

  return (
    <div>
      {/* Filter toolbar */}
      <div className="mb-6 flex flex-wrap items-center gap-2.5">
        {/* Status pills */}
        {STATUS_FILTERS.map((f) => (
          <button
            key={f.value}
            data-active={statusFilter === f.value}
            onClick={() => setStatusFilter(f.value)}
            className={`rounded-full border bg-transparent px-3.5 py-1.5 text-xs font-medium transition-all ${f.cls} ${
              statusFilter === f.value ? f.cls.split('data-[active=true]:').pop() ?? '' : ''
            }`}
          >
            {f.label}
          </button>
        ))}

        {/* Company search toggle */}
        <button
          onClick={() => { setShowSearch((s) => !s); if (showSearch) setCompanyFilter(''); }}
          className="ml-auto flex items-center gap-1.5 rounded-full border border-white/10 bg-white/5 px-3 py-1.5 text-xs text-slate-400 transition-all hover:border-white/20 hover:text-white"
        >
          <SlidersHorizontal className="h-3.5 w-3.5" />
          Filter
        </button>

        {/* Total count */}
        <span className="rounded-full border border-white/8 bg-white/5 px-3 py-1.5 text-xs tabular-nums text-slate-500">
          {total} lead{total !== 1 ? 's' : ''}
        </span>
      </div>

      {/* Company search bar */}
      {showSearch && (
        <div className="mb-5 flex items-center gap-2">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-500" />
            <input
              type="text"
              value={companyFilter}
              onChange={(e) => setCompanyFilter(e.target.value)}
              placeholder="Search by company name…"
              autoFocus
              className="w-full rounded-xl border border-white/10 bg-white/5 py-2.5 pl-9 pr-4 text-sm text-white placeholder-slate-600 transition-all focus:border-blue-500/40 focus:outline-none focus:ring-1 focus:ring-blue-500/20"
            />
          </div>
          {companyFilter && (
            <button
              onClick={() => setCompanyFilter('')}
              className="flex items-center gap-1 rounded-xl border border-white/10 bg-white/5 px-3 py-2.5 text-xs text-slate-400 hover:text-white"
            >
              <X className="h-3.5 w-3.5" /> Clear
            </button>
          )}
        </div>
      )}

      {/* Leads grid */}
      {leads.length === 0 ? (
        <EmptyState hasFilters={!!hasFilters} />
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {leads.map((lead) => (
            <LeadCard key={lead.id} lead={lead} />
          ))}
        </div>
      )}
    </div>
  );
};

function EmptyState({ hasFilters }: { hasFilters: boolean }) {
  return (
    <div className="flex h-72 flex-col items-center justify-center gap-4 rounded-2xl border border-dashed border-white/10 bg-white/2">
      <div className="flex h-14 w-14 items-center justify-center rounded-2xl border border-white/10 bg-white/5">
        <Inbox className="h-7 w-7 text-slate-500" />
      </div>
      <div className="text-center">
        <p className="text-sm font-medium text-slate-400">
          {hasFilters ? 'No leads match your filters' : 'No leads yet'}
        </p>
        <p className="mt-1 text-xs text-slate-600">
          {hasFilters
            ? 'Try adjusting or clearing your filters'
            : 'Paste a job URL above or click Discover Jobs to get started'}
        </p>
      </div>
    </div>
  );
}
