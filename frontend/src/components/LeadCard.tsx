import { useState } from 'react';
import { CheckCircle, Copy, ExternalLink, Loader2, User } from 'lucide-react';
import { Lead, useApproveLead, useUpdateDM } from '../api/queries';
import { useToast } from '../hooks/useToast';

type Verdict = Lead['match_verdict'];

// Card border + background gradient per verdict tier
const CARD_CLASS: Record<NonNullable<Verdict> | 'approved' | 'default', string> = {
  strong:   'card-strong',
  good:     'card-good',
  weak:     'card-weak',
  reject:   'border-gray-700/50 bg-gray-900/60',
  '':       'border-gray-700/50 bg-gray-900/60',
  approved: 'card-approved',
  default:  'border-gray-700/50 bg-gray-900/60',
};

// Score badge colours
const BADGE_CLASS: Record<NonNullable<Verdict>, string> = {
  strong: 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30',
  good:   'bg-blue-500/20 text-blue-300 border border-blue-500/30',
  weak:   'bg-amber-500/20 text-amber-300 border border-amber-500/30',
  reject: 'bg-red-500/20 text-red-300 border border-red-500/30',
  '':     'bg-gray-700/60 text-gray-400 border border-gray-600/30',
};

// Tech pill colour rotation — makes the stack visually interesting
const PILL_COLORS = [
  'bg-blue-500/15 text-blue-300 border border-blue-500/20',
  'bg-violet-500/15 text-violet-300 border border-violet-500/20',
  'bg-cyan-500/15 text-cyan-300 border border-cyan-500/20',
  'bg-indigo-500/15 text-indigo-300 border border-indigo-500/20',
  'bg-sky-500/15 text-sky-300 border border-sky-500/20',
  'bg-purple-500/15 text-purple-300 border border-purple-500/20',
];

function ScoreBadge({ score, verdict }: { score: number; verdict: Verdict }) {
  if (!score && !verdict) return null;
  const v = verdict ?? '';
  const label = { strong: 'Strong', good: 'Good', weak: 'Weak', reject: 'Reject', '': '' }[v];
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold tabular-nums ${BADGE_CLASS[v]}`}
      title={`Match score: ${score}/10`}
    >
      <span className="text-xs font-bold">{score > 0 ? score : '—'}</span>
      <span className="opacity-50">/10</span>
      {label && <span className="ml-0.5 opacity-75">· {label}</span>}
    </span>
  );
}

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
  const verdict = lead.match_verdict ?? '';
  const cardClass = isApproved ? CARD_CLASS.approved : (CARD_CLASS[verdict] ?? CARD_CLASS.default);

  const handleApproveAndCopy = async () => {
    try {
      await approve(lead.id);
      try {
        await navigator.clipboard.writeText(dmText);
        setCopied(true);
        setTimeout(() => setCopied(false), 2500);
      } catch {
        // Clipboard unavailable in insecure contexts
      }
    } catch (err) {
      toast(`Failed to approve: ${err instanceof Error ? err.message : 'Unknown error'}`);
    }
  };

  const handleDMBlur = () => {
    const original = lead.dm_edited || lead.dm_draft || '';
    if (dmText !== original) {
      saveDM({ id: lead.id, dm_edited: dmText }, { onError: () => toast('Failed to save DM draft') });
    }
  };

  return (
    <article
      className={`group relative flex flex-col gap-4 rounded-2xl border p-5 transition-all duration-300 hover:-translate-y-0.5 hover:shadow-xl ${cardClass}`}
    >
      {/* Header */}
      <div className="space-y-1">
        <div className="flex items-start justify-between gap-2">
          <h3 className="text-[15px] font-semibold leading-snug text-white group-hover:text-white/95">
            {lead.role || 'Unknown Role'}
          </h3>
          <ScoreBadge score={lead.match_score ?? 0} verdict={verdict as Verdict} />
        </div>

        <div className="flex items-center gap-2">
          <p className="text-sm font-medium text-slate-400">{lead.company || 'Unknown Company'}</p>
          {lead.job_url && (
            <a
              href={lead.job_url}
              target="_blank"
              rel="noopener noreferrer"
              className="ml-auto flex items-center gap-1 rounded-md border border-blue-500/20 bg-blue-500/10 px-1.5 py-0.5 text-[11px] text-blue-400 transition-all hover:border-blue-400/40 hover:bg-blue-500/20 hover:text-blue-300"
              aria-label="View job posting"
            >
              <ExternalLink className="h-3 w-3" />
              View
            </a>
          )}
        </div>
      </div>

      {/* Tech pills */}
      {techs.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {techs.slice(0, 6).map((tech, i) => (
            <span
              key={tech}
              className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium ${PILL_COLORS[i % PILL_COLORS.length]}`}
            >
              {tech}
            </span>
          ))}
          {techs.length > 6 && (
            <span className="rounded-full border border-gray-600/30 bg-gray-700/40 px-2.5 py-0.5 text-[11px] text-gray-500">
              +{techs.length - 6}
            </span>
          )}
        </div>
      )}

      {/* Target persona */}
      {lead.target_name && (
        <div className="flex items-center gap-2 rounded-lg border border-white/5 bg-white/3 px-3 py-2">
          <div className="flex h-6 w-6 flex-shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-blue-500/30 to-violet-500/30">
            <User className="h-3 w-3 text-blue-300" />
          </div>
          <span className="flex-1 truncate text-sm text-slate-300">{lead.target_name}</span>
          {lead.target_linkedin && (
            <a
              href={lead.target_linkedin}
              target="_blank"
              rel="noopener noreferrer"
              className="flex-shrink-0 text-blue-400 transition-colors hover:text-blue-300"
              aria-label="Open LinkedIn profile"
            >
              <ExternalLink className="h-3.5 w-3.5" />
            </a>
          )}
        </div>
      )}

      {/* Editable DM */}
      {dmText && (
        <div>
          <label className="mb-1.5 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-widest text-slate-500">
            <span className="h-1 w-1 rounded-full bg-violet-400" />
            DM Draft
          </label>
          <textarea
            value={dmText}
            onChange={(e) => setDmText(e.target.value)}
            onBlur={handleDMBlur}
            rows={4}
            maxLength={300}
            className="w-full resize-none rounded-xl border border-white/8 bg-black/30 p-3 font-mono text-[12px] text-slate-300 placeholder-slate-600 transition-all focus:border-violet-500/40 focus:bg-black/40 focus:outline-none focus:ring-1 focus:ring-violet-500/20"
          />
          <div className="mt-1 flex items-center justify-between">
            <div className="h-0.5 flex-1 overflow-hidden rounded-full bg-gray-800">
              <div
                className={`h-full rounded-full transition-all ${
                  dmText.length > 270 ? 'bg-red-400' : dmText.length > 200 ? 'bg-amber-400' : 'bg-violet-500'
                }`}
                style={{ width: `${(dmText.length / 300) * 100}%` }}
              />
            </div>
            <span className="ml-2 text-[10px] tabular-nums text-slate-600">{dmText.length}/300</span>
          </div>
        </div>
      )}

      {/* Status row */}
      <div className="flex items-center gap-2">
        <StatusBadge status={lead.status} isApproved={isApproved} />
        {lead.cv_id && (
          <span className="rounded-full border border-gray-700/50 bg-gray-800/50 px-2.5 py-0.5 text-[11px] text-gray-500">
            {lead.cv_id}
          </span>
        )}
      </div>

      {/* Action button */}
      <button
        onClick={handleApproveAndCopy}
        disabled={isPending || isApproved}
        className={`mt-auto flex w-full items-center justify-center gap-2 rounded-xl py-2.5 text-sm font-semibold text-white shadow-lg transition-all ${
          isApproved
            ? 'cursor-default bg-green-900/40 text-green-400 shadow-none'
            : copied
            ? 'bg-gradient-to-r from-emerald-600 to-green-500 shadow-emerald-500/20'
            : 'bg-gradient-to-r from-violet-600 to-blue-600 shadow-violet-500/20 hover:from-violet-500 hover:to-blue-500 hover:shadow-violet-500/30 disabled:cursor-not-allowed disabled:from-gray-700 disabled:to-gray-700 disabled:shadow-none disabled:text-gray-500'
        }`}
      >
        {isPending ? (
          <Loader2 className="h-4 w-4 animate-spin" />
        ) : copied ? (
          <><CheckCircle className="h-4 w-4" /> Copied to clipboard!</>
        ) : isApproved ? (
          <><CheckCircle className="h-4 w-4" /> Approved</>
        ) : (
          <><Copy className="h-4 w-4" /> Approve &amp; Copy DM</>
        )}
      </button>
    </article>
  );
};

function StatusBadge({ status }: { status: string; isApproved?: boolean }) {
  const map: Record<string, string> = {
    'Approved':        'bg-green-500/15 text-green-300 border border-green-500/25',
    'Awaiting Review': 'bg-violet-500/15 text-violet-300 border border-violet-500/25',
    'Good Match':      'bg-blue-500/15 text-blue-300 border border-blue-500/25',
    'Weak Match':      'bg-amber-500/15 text-amber-300 border border-amber-500/25',
  };
  const cls = map[status] ?? 'bg-gray-700/40 text-gray-400 border border-gray-600/30';
  return (
    <span className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium ${cls}`}>
      {status ?? 'Awaiting Review'}
    </span>
  );
}
