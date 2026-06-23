import { useState, useEffect, useRef } from 'react';
import type { CSSProperties, ChangeEvent, MouseEvent as ReactMouseEvent } from 'react';
import { createPortal } from 'react-dom';
import { ChevronDown, X } from 'lucide-react';

export interface SearchableSelectOption {
  value: string;
  label: string;
  group?: string;
}

interface SearchableSelectProps {
  id?: string;
  value: string;
  onChange: (value: string) => void;
  options: SearchableSelectOption[];
  placeholder?: string;
  groupBy?: boolean;
}

export function SearchableSelect({
  id,
  value,
  onChange,
  options,
  placeholder = 'Type to search...',
  groupBy = true,
}: SearchableSelectProps) {
  const selectedOption = options.find((opt) => opt.value === value);

  const [inputValue, setInputValue] = useState(selectedOption?.label ?? '');
  const [isOpen, setIsOpen] = useState(false);
  const [dropdownStyle, setDropdownStyle] = useState<CSSProperties>({});
  const containerRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const dropdownRef = useRef<HTMLDivElement>(null);

  // Keep input in sync when value changes externally
  useEffect(() => {
    setInputValue(selectedOption?.label ?? '');
  }, [value, selectedOption?.label]);

  const filteredOptions = inputValue && !selectedOption
    ? options.filter(
        (opt) =>
          opt.value.toLowerCase().includes(inputValue.toLowerCase()) ||
          opt.label.toLowerCase().includes(inputValue.toLowerCase())
      )
    : options;

  const groupedOptions = groupBy
    ? filteredOptions.reduce(
        (acc, opt) => {
          const group = opt.group ?? 'Other';
          if (!acc[group]) acc[group] = [];
          acc[group].push(opt);
          return acc;
        },
        {} as Record<string, SearchableSelectOption[]>
      )
    : { All: filteredOptions };

  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      const target = event.target as Node;
      const insideContainer = containerRef.current?.contains(target) ?? false;
      const insideDropdown = dropdownRef.current?.contains(target) ?? false;
      if (!insideContainer && !insideDropdown) {
        // Revert input to selected label if user typed but didn't select
        setInputValue(selectedOption?.label ?? '');
        setIsOpen(false);
      }
    }
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [selectedOption]);

  const handleInputChange = (e: ChangeEvent<HTMLInputElement>) => {
    setInputValue(e.target.value);
    // Clear the actual value so filtering kicks in
    if (selectedOption) onChange('');
    openDropdown();
  };

  const handleSelect = (opt: SearchableSelectOption) => {
    onChange(opt.value);
    setInputValue(opt.label);
    setIsOpen(false);
  };

  const handleClear = (e: ReactMouseEvent) => {
    e.stopPropagation();
    onChange('');
    setInputValue('');
    inputRef.current?.focus();
    openDropdown();
  };

  function openDropdown() {
    if (containerRef.current) {
      const rect = containerRef.current.getBoundingClientRect();
      setDropdownStyle({
        position: 'fixed',
        top: rect.bottom + 4,
        left: rect.left,
        width: rect.width,
        zIndex: 9999,
      });
    }
    setIsOpen(true);
  }

  return (
    <div ref={containerRef} className="relative w-full">
      <div className="relative">
        <input
          ref={inputRef}
          id={id}
          type="text"
          value={inputValue}
          onChange={handleInputChange}
          onFocus={() => openDropdown()}
          placeholder={placeholder}
          autoComplete="off"
          className="w-full border border-gray-300 rounded-md px-3 py-2 pr-16 text-sm focus:outline-none focus:border-blue-500"
        />
        <div className="absolute inset-y-0 right-0 flex items-center pr-2 gap-1">
          {value && (
            <button type="button" onClick={handleClear} className="text-gray-400 hover:text-gray-600 focus:outline-none">
              <X className="h-4 w-4" />
            </button>
          )}
          <button
            type="button"
            tabIndex={-1}
            onClick={() => { if (isOpen) { setIsOpen(false); } else { openDropdown(); } inputRef.current?.focus(); }}
            className="text-gray-400 hover:text-gray-600 focus:outline-none"
          >
            <ChevronDown className={`h-4 w-4 transition-transform ${isOpen ? 'rotate-180' : ''}`} />
          </button>
        </div>
      </div>

      {isOpen && createPortal(
        <div ref={dropdownRef} className="bg-white border border-gray-300 rounded-md shadow-lg" style={dropdownStyle}>
          <div className="max-h-52 overflow-y-auto">
            {Object.entries(groupedOptions).length === 0 || filteredOptions.length === 0 ? (
              <div className="p-4 text-sm text-gray-500 text-center">No matching options</div>
            ) : (
              Object.entries(groupedOptions).map(([group, groupOptions]) => (
                <div key={group}>
                  {groupBy && (
                    <div className="px-3 py-1.5 text-xs font-semibold text-gray-500 bg-gray-50 border-b border-gray-100">
                      {group}
                    </div>
                  )}
                  {groupOptions.map((opt) => (
                    <button
                      key={opt.value}
                      type="button"
                      onMouseDown={(e) => e.preventDefault()}
                      onClick={() => handleSelect(opt)}
                      className={`w-full text-left px-3 py-2 text-sm hover:bg-blue-50 transition-colors ${
                        value === opt.value ? 'bg-blue-100 text-blue-900 font-medium' : 'text-gray-900'
                      }`}
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>
              ))
            )}
          </div>
        </div>,
        document.body
      )}
    </div>
  );
}
