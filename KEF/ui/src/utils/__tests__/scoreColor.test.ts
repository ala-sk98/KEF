import { describe, test, expect } from 'vitest';
import { scoreColorClass, scoreTextColor } from '../scoreColor';

describe('scoreColorClass', () => {
  test('returns green classes for scores >= 0.8', () => {
    expect(scoreColorClass(0.8)).toBe('bg-green-100 text-green-800');
    expect(scoreColorClass(0.9)).toBe('bg-green-100 text-green-800');
    expect(scoreColorClass(1.0)).toBe('bg-green-100 text-green-800');
  });

  test('returns yellow classes for 0.7 <= score < 0.8', () => {
    expect(scoreColorClass(0.7)).toBe('bg-yellow-100 text-yellow-800');
    expect(scoreColorClass(0.75)).toBe('bg-yellow-100 text-yellow-800');
    expect(scoreColorClass(0.799)).toBe('bg-yellow-100 text-yellow-800');
  });

  test('returns red classes for scores < 0.7', () => {
    expect(scoreColorClass(0.0)).toBe('bg-red-100 text-red-800');
    expect(scoreColorClass(0.5)).toBe('bg-red-100 text-red-800');
    expect(scoreColorClass(0.699)).toBe('bg-red-100 text-red-800');
  });

  test('returns neutral gray classes for null', () => {
    expect(scoreColorClass(null)).toBe('bg-gray-100 text-gray-800');
  });

  test('returns neutral gray classes for undefined', () => {
    expect(scoreColorClass(undefined)).toBe('bg-gray-100 text-gray-800');
  });

  test('returns neutral gray classes for NaN', () => {
    expect(scoreColorClass(Number.NaN)).toBe('bg-gray-100 text-gray-800');
  });

  test('boundary at exactly 0.8 is green', () => {
    expect(scoreColorClass(0.8)).toBe('bg-green-100 text-green-800');
  });

  test('boundary at exactly 0.7 is yellow', () => {
    expect(scoreColorClass(0.7)).toBe('bg-yellow-100 text-yellow-800');
  });
});

describe('scoreTextColor', () => {
  test('returns green text for scores >= 0.8', () => {
    expect(scoreTextColor(0.8)).toBe('text-green-600');
    expect(scoreTextColor(0.95)).toBe('text-green-600');
    expect(scoreTextColor(1.0)).toBe('text-green-600');
  });

  test('returns yellow text for 0.7 <= score < 0.8', () => {
    expect(scoreTextColor(0.7)).toBe('text-yellow-600');
    expect(scoreTextColor(0.75)).toBe('text-yellow-600');
    expect(scoreTextColor(0.799)).toBe('text-yellow-600');
  });

  test('returns red text for scores < 0.7', () => {
    expect(scoreTextColor(0.0)).toBe('text-red-600');
    expect(scoreTextColor(0.5)).toBe('text-red-600');
    expect(scoreTextColor(0.699)).toBe('text-red-600');
  });

  test('returns neutral gray text for null', () => {
    expect(scoreTextColor(null)).toBe('text-gray-600');
  });

  test('returns neutral gray text for undefined', () => {
    expect(scoreTextColor(undefined)).toBe('text-gray-600');
  });

  test('returns neutral gray text for NaN', () => {
    expect(scoreTextColor(Number.NaN)).toBe('text-gray-600');
  });

  test('boundary at exactly 0.8 is green', () => {
    expect(scoreTextColor(0.8)).toBe('text-green-600');
  });

  test('boundary at exactly 0.7 is yellow', () => {
    expect(scoreTextColor(0.7)).toBe('text-yellow-600');
  });
});
