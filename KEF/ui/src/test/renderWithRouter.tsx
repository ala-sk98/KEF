import React from 'react';
import { render, RenderOptions } from '@testing-library/react';
import { MemoryRouter, MemoryRouterProps } from 'react-router-dom';

export function renderWithRouter(
  ui: React.ReactElement,
  options?: RenderOptions & { routerProps?: MemoryRouterProps }
) {
  const { routerProps, ...renderOptions } = options ?? {};
  return render(
    <MemoryRouter {...routerProps}>{ui}</MemoryRouter>,
    renderOptions
  );
}
