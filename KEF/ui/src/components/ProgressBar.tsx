import React from 'react';

interface ProgressBarProps {
  progress: number;
  message?: string;
}

export const ProgressBar: React.FC<ProgressBarProps> = ({ progress, message }) => {
  const clamped = Math.min(1, Math.max(0, progress));
  const percent = Math.round(clamped * 100);

  return (
    <div>
      <div className="flex items-center justify-between mb-1">
        <span className="text-sm font-medium text-gray-700">{percent}%</span>
      </div>
      <div
        className="w-full bg-gray-200 rounded-full h-2.5"
        role="progressbar"
        aria-valuenow={percent}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <div
          className="bg-blue-600 h-2.5 rounded-full transition-all duration-300"
          style={{ width: `${percent}%` }}
        />
      </div>
      {message && (
        <p className="mt-1 text-sm text-gray-500">{message}</p>
      )}
    </div>
  );
};
