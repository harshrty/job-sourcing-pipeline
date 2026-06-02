import { useState } from 'react';
import { CheckCircle, Copy, ExternalLink, Loader2 } from 'lucide-react';
import { Lead, useApproveLead, useUpdateDM } from '../api/queries';
import { useToast } from '../hooks/useToast';

interface Props {
  lead: Lead;
}

export const LeadCard = ({ lead }: Props) => {
  const toast = useToast();
  const [dmText, setDmText] = useState(lead.dm_edited || lead.dm_draft || '');
  const [copied, setCopied] = useState(false);
  const { mutateAsync: approve, isPending } = useApproveLead();
  const { mutate: saveDM } = useUpdateDM();

  const techs = (lead.tech_stack ?? '')
    .split(',')
    .map((t) => t.trim())
    .filter(Boolean);

  const isApproved = lead.status === 'Approved';

  const handleApproveAndCopy = async () => {
    try {
      await approve(lead.id);
      try {
        await navigator.clipboard.writeText(dmText);
        setCopied(true);
        setTimeout(() => setCopied(false), 2500);
      } catch {
        // Clipboard unavailable in insecure contexts — silently ignore
      }
    } catch (err) {
      toast(`Failed to approve: ${err instanceof Error ? err.message : 'Unknown error'}`);
    }
  };

  const handleDMBlur = () => {
    const original = lead.dm_edited || lead.dm_draft || '';
    if (dmText !== original) {
      saveDM(
        { id: lead.id, dm_edited: dmText },
        {
          onError: () => toast('Failed to save DM draft'),
        },
      );
    }
  };

  return (
    <article
      className={`flex flex-col gap-4 rounded-xl border p-5 transition-colors ${
        isApproved
          ? 'border-green-700/60 bg-gray-800'
          : 'border-gray-700 bg-gray-800 hover:border-gray-600'
      }`}
    >
      {/* Header */}
      <div>
        <h3 className="text-base font-semibold leading-snug text-white">{lead.role}</h3>
        <div className="mt-0.5 flex items-center gap-2">
          <p className="text-sm text-gray-400">{lead.company}</p>
          {lead.job_url && (
            <a
              href={lead.job_url}
              target="_blank"
              rel="noopener noreferrer"
              className="text-blue-400 transition-colors hover:text-blue-300"
              aria-label="View job posting"
            >
              <ExternalLink className="h-3.5 w-3.5" />
            </a>
          )}
        </div>
      </div>

      {/* Tech pills */}
      {techs.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {techs.map((tech) => (
            <span
              key={tech}
              className="rounded-full bg-blue-900 px-2.5 py-0.5 text-xs font-medium text-blue-100"
            >
              {tech}
            </span>
          ))}
        </div>
      )}

      {/* Target persona */}
      {lead.target_name && (
        <div className="flex items-center gap-1.5 text-sm">
          <span className="text-gray-300">{lead.target_name}</span>
          {lead.target_linkedin && (
            <a
              href={lead.target_linkedin}
              target="_blank"
              rel="noopener noreferrer"
              className="ml-auto text-blue-400 transition-colors hover:text-blue-300"
              aria-label="Open LinkedIn profile"
            >
              <ExternalLink className="h-3.5 w-3.5" />
            </a>
          )}
        </div>
      )}

      {/* Editable DM — auto-saves on blur */}
      <div>
        <label className="mb-1 block text-xs text-gray-500">DM Draft</label>
        <textarea
          value={dmText}
          onChange={(e) => setDmText(e.target.value)}
          onBlur={handleDMBlur}
          rows={4}
          maxLength={300}
          className="w-full resize-none rounded-lg border border-gray-600 bg-gray-700 p-3 text-sm text-gray-200 transition focus:border-blue-500 focus:outline-none"
        />
        <p className="mt-1 text-right text-xs text-gray-500">{dmText.length}/300</p>
      </div>

      {/* Status + CV tag */}
      <div className="flex items-center gap-2">
        <span
          className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
            isApproved
              ? 'bg-green-900 text-green-300'
              : 'bg-yellow-900/70 text-yellow-300'
          }`}
        >
          {lead.status ?? 'Awaiting Review'}
        </span>
        {lead.cv_id && (
          <span className="rounded-full bg-gray-700 px-2.5 py-0.5 text-xs text-gray-400">
            {lead.cv_id}
          </span>
        )}
      </div>

      {/* Action */}
      <button
        onClick={handleApproveAndCopy}
        disabled={isPending || isApproved}
        className="flex w-full items-center justify-center gap-2 rounded-lg bg-emerald-600 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-emerald-500 disabled:cursor-not-allowed disabled:bg-gray-700 disabled:text-gray-500"
      >
        {isPending ? (
          <Loader2 className="h-4 w-4 animate-spin" />
        ) : copied ? (
          <>
            <CheckCircle className="h-4 w-4" /> Copied!
          </>
        ) : isApproved ? (
          <>
            <CheckCircle className="h-4 w-4" /> Approved
          </>
        ) : (
          <>
            <Copy className="h-4 w-4" /> Approve &amp; Copy DM
          </>
        )}
      </button>
    </article>
  );
};
