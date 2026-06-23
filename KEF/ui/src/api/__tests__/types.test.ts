import { expectTypeOf } from 'vitest';
import type {
  ApiHealthResponse,
  ApiEvaluationListResponse,
  ApiMetricsResponse,
  ApiResponseItem,
  ApiResponsesResponse,
} from '../types';
import {
  healthFixture,
  evaluationListFixture,
  metricsFixture,
  responseItemFixture,
  responsesFixture,
} from '../../test/fixtures/apiFixtures';

describe('API type definitions', () => {
  test('ApiHealthResponse matches fixture shape', () => {
    expectTypeOf(healthFixture).toMatchTypeOf<ApiHealthResponse>();
  });

  test('ApiEvaluationListResponse matches fixture shape', () => {
    expectTypeOf(evaluationListFixture).toMatchTypeOf<ApiEvaluationListResponse>();
  });

  test('ApiMetricsResponse matches fixture shape', () => {
    expectTypeOf(metricsFixture).toMatchTypeOf<ApiMetricsResponse>();
  });

  test('ApiResponseItem matches fixture shape', () => {
    expectTypeOf(responseItemFixture).toMatchTypeOf<ApiResponseItem>();
  });

  test('ApiResponsesResponse matches fixture shape', () => {
    expectTypeOf(responsesFixture).toMatchTypeOf<ApiResponsesResponse>();
  });
});
