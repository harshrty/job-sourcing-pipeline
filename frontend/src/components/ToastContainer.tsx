import { X } from 'lucide-react';
import { useToastStore } from '../hooks/useToast';

export const ToastContainer = () => {
  const { toasts, removeToast } = useToastStore();

  if (toasts.length === 0) return null;

  return (
    <div className="fixed bottom-4 right-4 z-[100] flex flex-col gap-2 max-w-sm">
      {toasts.map((t) => (
        <div
          key={t.id}
          className={`flex items-center gap-3 rounded-lg px-4 py-3 shadow-xl text-sm font-medium text-white animate-in slide-in-from-right ${
            t.type === 'error'
              ? 'bg-red-700'
              : t.type === 'success'
              ? 'bg-emerald-700'
              : 'bg-gray-700'
          }`}
        >
          <span className="flex-1">{t.message}</span>
          <button
            onClick={() => removeToast(t.id)}
            className="flex-shrink-0 rounded p-0.5 hover:bg-white/20 transition-colors"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      ))}
    </div>
  );
};
