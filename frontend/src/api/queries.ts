import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiClient } from './client';

export interface Lead {
  Company: string;
  Role: string;
  'Job URL': string;
  'Target Name': string;
  'Target LinkedIn': string;
  'Tech Stack': string;
  'CV ID': string;
  'DM Draft': string;
  Status: string;
  'Date Added': string;
  row_index: number;
}

export interface TriggerResult {
  status: string;
  is_match: boolean;
  rejection_reason: string;
  logs: string[];
}

export const LEADS_KEY = ['leads'] as const;

export const useLeads = () =>
  useQuery({
    queryKey: LEADS_KEY,
    queryFn: async () => {
      const { data } = await apiClient.get<{ leads: Lead[] }>('/api/leads');
      return data.leads;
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
    mutationFn: async (rowIndex: number) => {
      const { data } = await apiClient.post('/api/leads/approve', { row_index: rowIndex });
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
