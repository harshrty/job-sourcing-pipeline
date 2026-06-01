import { Inbox, Loader2 } from 'lucide-react';
import { useLeads } from '../api/queries';
import { LeadCard } from './LeadCard';

export const Dashboard = () => {
  const { data: leads, isLoading, error } = useLeads();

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

  if (!leads || leads.length === 0) {
    return (
      <div className="flex h-64 flex-col items-center justify-center gap-3 text-gray-500">
        <Inbox className="h-12 w-12" />
        <p className="text-sm">No leads yet. Paste a job URL above and hit Trigger Pipeline.</p>
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
      {leads.map((lead) => (
        <LeadCard key={lead.row_index} lead={lead} />
      ))}
    </div>
  );
};
