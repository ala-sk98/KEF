import { useState, useEffect } from 'react';
import type { ApiDocTypesConfigResponse } from '../../api/types';
import { fetchDocTypeConfig } from '../../api/client';
import type { SearchableSelectOption } from './SearchableSelect';

export function useDocTypeConfig(active: boolean) {
  const [config, setConfig] = useState<ApiDocTypesConfigResponse | null>(null);

  useEffect(() => {
    if (!active || config) return;
    fetchDocTypeConfig()
      .then(setConfig)
      .catch(() => {});
  }, [active, config]);

  return config;
}

export function getDocTypeOptions(
  config: ApiDocTypesConfigResponse | null
): SearchableSelectOption[] {
  if (!config) return [];

  const options: SearchableSelectOption[] = [];

  if (config.groups) {
    // Add document types sorted ascending by label
    [...config.groups.documents.types]
      .sort((a, b) => a.localeCompare(b))
      .forEach((type) => {
        options.push({
          value: type,
          label: type.charAt(0).toUpperCase() + type.slice(1),
          group: config.groups?.documents.label || 'Documents',
        });
      });

  } else {
    // Fallback for flat structure sorted ascending
    [...config.doc_types]
      .sort((a, b) => a.localeCompare(b))
      .forEach((type) => {
        options.push({
          value: type,
          label: type,
        });
      });
  }

  return options;
}

export function renderDocTypeOptions(config: ApiDocTypesConfigResponse | null) {
  if (!config) return null;

  const { groups } = config;
  if (groups) {
    return (
      <>
        <optgroup label={groups.documents.label}>
          {groups.documents.types.map((t) => (
            <option key={t} value={t}>{t}</option>
          ))}
        </optgroup>
      </>
    );
  }

  return config.doc_types.map((t) => (
    <option key={t} value={t}>{t}</option>
  ));
}
