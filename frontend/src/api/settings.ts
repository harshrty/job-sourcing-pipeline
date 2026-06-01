import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiClient } from './client';

export interface CVMeta {
  id: string;
  label: string;
  filename: string;
  is_active: boolean;
}

export interface AppSettings {
  experience_label: string;
  experience_max_years: number;
  cities: string[];
  tech_stack: string[];
  cvs: CVMeta[];
}

export const SETTINGS_KEY = ['settings'] as const;
export const CVS_KEY = ['cvs'] as const;

export const EXPERIENCE_OPTIONS = [
  { label: 'Fresher (0-1 yr)', value: 1 },
  { label: 'Junior (0-2 yrs)', value: 2 },
  { label: 'Entry-level (0-3 yrs)', value: 3 },
] as const;

export const ALL_CITIES = [
  'Bangalore',
  'Delhi',
  'Gurugram',
  'Pune',
  'Hyderabad',
  'Chennai',
] as const;

export const useSettings = () =>
  useQuery({
    queryKey: SETTINGS_KEY,
    queryFn: async () => {
      const { data } = await apiClient.get<AppSettings>('/api/settings');
      return data;
    },
    staleTime: 30_000,
  });

export const useSaveSettings = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (settings: Omit<AppSettings, 'cvs'>) => {
      const { data } = await apiClient.put<AppSettings>('/api/settings', settings);
      return data;
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: SETTINGS_KEY });
    },
  });
};

export const useUploadCV = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ slot, label, file }: { slot: number; label: string; file: File }) => {
      const form = new FormData();
      form.append('slot', String(slot));
      form.append('label', label);
      form.append('file', file);
      const { data } = await apiClient.post<CVMeta>('/api/cvs/upload', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      return data;
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: SETTINGS_KEY });
      qc.invalidateQueries({ queryKey: CVS_KEY });
    },
  });
};

export const useDeleteCV = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (cvId: string) => {
      const { data } = await apiClient.delete(`/api/cvs/${cvId}`);
      return data;
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: SETTINGS_KEY });
      qc.invalidateQueries({ queryKey: CVS_KEY });
    },
  });
};
