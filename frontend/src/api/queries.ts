import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiClient } from './client';

export interface Lead {
  id: number;
  company: string;
  role: string;
  job_url: string;
  target_name: string;
  target_linkedin: string;
  tech_stack: string;
  cv_id: string;
  dm_draft: string;
  dm_edited: string;
  status: string;
  match_score: number;
  match_verdict: 'strong' | 'good' | 'weak' | 'reject' | '';
  date_added: string;
  updated_at: string;
}

export interface TriggerResult {
  status: string;
  is_match: boolean;
  rejection_reason: string;
  match_score: number;
  match_verdict: string;
  logs: string[];
}

export interface LeadsResponse {
  leads: Lead[];
  total: number;
  page: number;
  page_size: number;
}

export interface LeadFilters {
  status?: string;
  company?: string;
  page?: number;
}

export const LEADS_KEY = ['leads'] as const;

export const useLeads = (filters?: LeadFilters) =>
  useQuery({
    queryKey: [...LEADS_KEY, filters],
    queryFn: async () => {
      const { data } = await apiClient.get<LeadsResponse>('/api/leads', {
        params: {
          status: filters?.status || undefined,
          company: filters?.company || undefined,
          page: filters?.page || 1,
        },
      });
      return data;
    },
    refetchInterval: 8_000,
    staleTime: 4_000,
  });

export const useTriggerPipeline = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (url: string) => {
      const { data } = await apiClient.post<TriggerResult>('/api/trigger', { url });
      return data;
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: LEADS_KEY });
    },
  });
};

export const useApproveLead = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (id: number) => {
      const { data } = await apiClient.post('/api/leads/approve', { id });
      return data;
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: LEADS_KEY });
    },
  });
};

export const useUpdateDM = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, dm_edited }: { id: number; dm_edited: string }) => {
      const { data } = await apiClient.put(`/api/leads/${id}/dm`, { dm_edited });
      return data;
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: LEADS_KEY });
    },
  });
};

export interface DiscoveryStatus {
  running: boolean;
  found: number;
  new: number;
  processed: number;
  matched: number;
  logs: string[];
  error: string | null;
  started_at: string | null;
  finished_at: string | null;
}

export const DISCOVERY_STATUS_KEY = ['discovery-status'] as const;

export const useDiscoveryStatus = (enabled: boolean) =>
  useQuery({
    queryKey: DISCOVERY_STATUS_KEY,
    queryFn: async () => {
      const { data } = await apiClient.get<DiscoveryStatus>('/api/discover/status');
      return data;
    },
    refetchInterval: enabled ? 3_000 : false,
    staleTime: 1_000,
  });

export const useDiscover = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      const { data } = await apiClient.post('/api/discover', {});
      return data;
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: DISCOVERY_STATUS_KEY });
    },
  });
};
