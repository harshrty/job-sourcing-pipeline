import { useEffect, useRef, useState } from 'react';
import { Loader2, Plus, Trash2, Upload, X } from 'lucide-react';
import {
  ALL_CITIES,
  EXPERIENCE_OPTIONS,
  useDeleteCV,
  useSettings,
  useSaveSettings,
  useUploadCV,
} from '../api/settings';
import { useSettingsStore } from '../store/useSettingsStore';

export const SettingsModal = () => {
  const { isSettingsOpen, closeSettings } = useSettingsStore();
  const { data: settings, isLoading } = useSettings();
  const saveSettings = useSaveSettings();
  const uploadCV = useUploadCV();
  const deleteCV = useDeleteCV();

  const [expLabel, setExpLabel] = useState('Junior (0-2 yrs)');
  const [cities, setCities] = useState<string[]>(['Bangalore']);
  const [techStack, setTechStack] = useState<string[]>([]);
  const [newTech, setNewTech] = useState('');
  const [saveMsg, setSaveMsg] = useState('');

  const [cv0Label, setCv0Label] = useState('');
  const [cv1Label, setCv1Label] = useState('');
  const [cv2Label, setCv2Label] = useState('');
  const cvLabelState = [
    { label: cv0Label, setLabel: setCv0Label },
    { label: cv1Label, setLabel: setCv1Label },
    { label: cv2Label, setLabel: setCv2Label },
  ];

  const fileRef0 = useRef<HTMLInputElement>(null);
  const fileRef1 = useRef<HTMLInputElement>(null);
  const fileRef2 = useRef<HTMLInputElement>(null);
  const fileRefs = [fileRef0, fileRef1, fileRef2];

  useEffect(() => {
    if (settings) {
      setExpLabel(settings.experience_label);
      setCities(settings.cities);
      setTechStack(settings.tech_stack);
    }
  }, [settings]);

  if (!isSettingsOpen) return null;

  const toggleCity = (city: string) =>
    setCities((prev) =>
      prev.includes(city) ? prev.filter((c) => c !== city) : [...prev, city]
    );

  const addTech = () => {
    const t = newTech.trim();
    if (t && !techStack.includes(t)) {
      setTechStack((prev) => [...prev, t]);
    }
    setNewTech('');
  };

  const removeTech = (tech: string) =>
    setTechStack((prev) => prev.filter((t) => t !== tech));

  const handleSave = async () => {
    const expOption = EXPERIENCE_OPTIONS.find((o) => o.label === expLabel);
    await saveSettings.mutateAsync({
      experience_label: expLabel,
      experience_max_years: expOption?.value ?? 2,
      cities,
      tech_stack: techStack,
    });
    setSaveMsg('Saved!');
    setTimeout(() => setSaveMsg(''), 2000);
  };

  const handleFileChange = async (slot: number, e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const label = cvLabelState[slot].label || file.name.replace(/\.[^/.]+$/, '');
    await uploadCV.mutateAsync({ slot, label, file });
    e.target.value = '';
  };

  const cvSlots = settings?.cvs ?? [];
  const getCVForSlot = (slot: number) => cvSlots.find((c) => c.id === `cv_${slot}`);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4"
      onClick={(e) => e.target === e.currentTarget && closeSettings()}
    >
      <div className="w-full max-w-xl rounded-2xl border border-gray-700 bg-gray-900 shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-gray-700 px-6 py-4">
          <h2 className="text-lg font-semibold text-white">Pipeline Settings</h2>
          <button
            onClick={closeSettings}
            className="rounded-lg p-1.5 text-gray-400 transition-colors hover:bg-gray-800 hover:text-white"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {isLoading ? (
          <div className="flex items-center justify-center py-16">
            <Loader2 className="h-6 w-6 animate-spin text-gray-400" />
          </div>
        ) : (
          <div className="max-h-[70vh] overflow-y-auto px-6 py-5 space-y-6">

            {/* Experience Range */}
            <section>
              <h3 className="mb-2 text-sm font-medium text-gray-300">Experience Range</h3>
              <div className="flex gap-2">
                {EXPERIENCE_OPTIONS.map((opt) => (
                  <button
                    key={opt.label}
                    onClick={() => setExpLabel(opt.label)}
                    className={`flex-1 rounded-lg border px-3 py-2 text-sm transition-colors ${
                      expLabel === opt.label
                        ? 'border-blue-500 bg-blue-900/50 text-blue-300'
                        : 'border-gray-600 bg-gray-800 text-gray-300 hover:border-gray-500'
                    }`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            </section>

            {/* Cities */}
            <section>
              <h3 className="mb-2 text-sm font-medium text-gray-300">
                Target Cities <span className="text-gray-500">(select all that apply)</span>
              </h3>
              <div className="flex flex-wrap gap-2">
                {ALL_CITIES.map((city) => (
                  <button
                    key={city}
                    onClick={() => toggleCity(city)}
                    className={`rounded-full border px-3 py-1 text-sm transition-colors ${
                      cities.includes(city)
                        ? 'border-emerald-500 bg-emerald-900/50 text-emerald-300'
                        : 'border-gray-600 bg-gray-800 text-gray-400 hover:border-gray-500'
                    }`}
                  >
                    {city}
                  </button>
                ))}
              </div>
              {cities.length === 0 && (
                <p className="mt-1 text-xs text-yellow-400">Select at least one city.</p>
              )}
            </section>

            {/* Tech Stack */}
            <section>
              <h3 className="mb-2 text-sm font-medium text-gray-300">Tech Stack</h3>
              <div className="flex flex-wrap gap-1.5 mb-2">
                {techStack.map((tech) => (
                  <span
                    key={tech}
                    className="flex items-center gap-1 rounded-full bg-blue-900 pl-2.5 pr-1 py-0.5 text-xs font-medium text-blue-100"
                  >
                    {tech}
                    <button
                      onClick={() => removeTech(tech)}
                      className="rounded-full p-0.5 hover:bg-blue-700"
                    >
                      <X className="h-3 w-3" />
                    </button>
                  </span>
                ))}
              </div>
              <div className="flex gap-2">
                <input
                  type="text"
                  value={newTech}
                  onChange={(e) => setNewTech(e.target.value)}
                  onKeyDown={(e) => e.key === 'Enter' && addTech()}
                  placeholder="Add technology…"
                  className="flex-1 rounded-lg border border-gray-600 bg-gray-800 px-3 py-1.5 text-sm text-gray-200 placeholder-gray-500 focus:border-blue-500 focus:outline-none"
                />
                <button
                  onClick={addTech}
                  className="rounded-lg bg-gray-700 px-3 py-1.5 text-sm text-gray-300 hover:bg-gray-600"
                >
                  <Plus className="h-4 w-4" />
                </button>
              </div>
            </section>

            {/* CVs */}
            <section>
              <h3 className="mb-2 text-sm font-medium text-gray-300">CV Upload</h3>
              <div className="space-y-3">
                {[0, 1, 2].map((slot) => {
                  const existing = getCVForSlot(slot);
                  const isPrimary = slot === 0;
                  return (
                    <div key={slot} className="rounded-lg border border-gray-700 bg-gray-800 p-3">
                      <div className="flex items-center justify-between mb-2">
                        <span className="text-xs font-medium text-gray-400">
                          {isPrimary ? 'Primary CV (required)' : `Optional CV ${slot}`}
                        </span>
                        {existing && (
                          <button
                            onClick={() => deleteCV.mutate(existing.id)}
                            className="rounded p-1 text-red-400 hover:bg-red-900/30"
                            disabled={deleteCV.isPending}
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        )}
                      </div>

                      {existing ? (
                        <div className="flex items-center gap-2">
                          <span className="flex-1 truncate text-sm text-gray-200">{existing.label}</span>
                          <span className="text-xs text-gray-500">{existing.filename}</span>
                        </div>
                      ) : (
                        <>
                          <input
                            type="text"
                            value={cvLabelState[slot].label}
                            onChange={(e) => cvLabelState[slot].setLabel(e.target.value)}
                            placeholder={`Label (e.g. "Frontend Engineer")`}
                            className="mb-2 w-full rounded border border-gray-600 bg-gray-700 px-2.5 py-1.5 text-sm text-gray-200 placeholder-gray-500 focus:border-blue-500 focus:outline-none"
                          />
                          <button
                            onClick={() => fileRefs[slot].current?.click()}
                            disabled={uploadCV.isPending}
                            className="flex items-center gap-2 rounded-lg border border-dashed border-gray-600 px-3 py-2 text-sm text-gray-400 transition-colors hover:border-gray-400 hover:text-gray-300 w-full justify-center"
                          >
                            {uploadCV.isPending ? (
                              <Loader2 className="h-4 w-4 animate-spin" />
                            ) : (
                              <Upload className="h-4 w-4" />
                            )}
                            Upload PDF or DOCX
                          </button>
                          <input
                            ref={fileRefs[slot]}
                            type="file"
                            accept=".pdf,.docx"
                            className="hidden"
                            onChange={(e) => handleFileChange(slot, e)}
                          />
                        </>
                      )}
                    </div>
                  );
                })}
              </div>
            </section>
          </div>
        )}

        {/* Footer */}
        <div className="flex items-center justify-end gap-3 border-t border-gray-700 px-6 py-4">
          {saveMsg && <span className="text-sm text-emerald-400">{saveMsg}</span>}
          <button
            onClick={closeSettings}
            className="rounded-lg border border-gray-600 px-4 py-2 text-sm text-gray-300 transition-colors hover:bg-gray-800"
          >
            Close
          </button>
          <button
            onClick={handleSave}
            disabled={saveSettings.isPending || cities.length === 0 || techStack.length === 0}
            className="flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-emerald-500 disabled:cursor-not-allowed disabled:bg-gray-700 disabled:text-gray-500"
          >
            {saveSettings.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
            Save Settings
          </button>
        </div>
      </div>
    </div>
  );
};
