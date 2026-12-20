import { useQuery } from '@tanstack/react-query';
import { apiClient } from '@/api/client';
import type { PaginatedRecommendedJobResponse } from '@/api/types';
import { useAuth } from './useAuth';

export function useRecommendations(page = 1, size = 20) {
  const { user, isLoading: checkingSession } = useAuth();
  const query = useQuery({
    queryKey: ['recommendations', user?.id ?? 'public', page, size],
    enabled: !checkingSession,
    queryFn: async (): Promise<PaginatedRecommendedJobResponse> => {
      const path = user ? '/v1/recommendations' : '/v1/recommendations/public';
      const { data } = await apiClient.get<PaginatedRecommendedJobResponse>(path, {
        params: { page, size },
      });
      return data;
    },
  });

  return {
    data: query.data,
    isLoading: checkingSession || query.isLoading,
    isError: query.isError,
    isOwner: !!user,
  };
}
