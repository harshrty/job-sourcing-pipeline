import { useState } from 'react';
import { Inbox, Loader2, X } from 'lucide-react';
import { LeadFilters, useLeads } from '../api/queries';
import { LeadCard } from './LeadCard';

export const Dashboard = () => {
  const [statusFilter, setStatusFilter] = useState('');
  const [companyFilter, setCompanyFilter] = useState('');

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
        <Loader2 className="h-8 w-8 animate-spin text-blue-400" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex h-64 items-center justify-center text-sm text-red-400">
        Failed to load leads — is the backend running on port 8000?
      </div>
    );
  }

  const hasFilters = statusFilter || companyFilter;

  return (
    <div>
      {/* Filter bar */}
      <div className="mb-5 flex flex-wrap items-center gap-3">
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-gray-600 bg-gray-800 px-3 py-2 text-sm text-gray-200 focus:border-blue-500 focus:outline-none"
        >
          <option value="">All Statuses</option>
          <option value="Awaiting Review">Awaiting Review</option>
          <option value="Approved">Approved</option>
        </select>

        <input
          type="text"
          value={companyFilter}
          onChange={(e) => setCompanyFilter(e.target.value)}
          placeholder="Filter by company…"
          className="flex-1 min-w-[180px] rounded-lg border border-gray-600 bg-gray-800 px-3 py-2 text-sm text-gray-200 placeholder-gray-500 focus:border-blue-500 focus:outline-none"
        />

        {hasFilters && (
          <button
            onClick={() => { setStatusFilter(''); setCompanyFilter(''); }}
            className="flex items-center gap-1 text-xs text-gray-400 hover:text-white transition-colors"
          >
            <X className="h-3.5 w-3.5" /> Clear
          </button>
        )}

        <span className="text-xs text-gray-500 ml-auto">
          {total} lead{total !== 1 ? 's' : ''}
        </span>
      </div>

      {leads.length === 0 ? (
        <div className="flex h-64 flex-col items-center justify-center gap-3 text-gray-500">
          <Inbox className="h-12 w-12" />
          <p className="text-sm">
            {hasFilters
              ? 'No leads match your filters.'
              : 'No leads yet. Paste a job URL above and hit Trigger Pipeline.'}
          </p>
        </div>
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
