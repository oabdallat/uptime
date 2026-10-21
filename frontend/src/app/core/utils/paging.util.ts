import { EMPTY, Observable, expand, map, reduce } from 'rxjs';
import { PagedResponse } from '../dtos/paged-response.dto';

export const PICKER_PAGE_SIZE = 100;

export function fetchAllPages<T>(
  fetchPage: (pageNo: number, pageSize: number) => Observable<PagedResponse<T>>,
): Observable<T[]> {
  return fetchPage(1, PICKER_PAGE_SIZE).pipe(
    expand((page) =>
      page.pageNo * page.pageSize < page.totalCount
        ? fetchPage(page.pageNo + 1, PICKER_PAGE_SIZE)
        : EMPTY,
    ),
    map((page) => page.data),
    reduce((all, items) => [...all, ...items], [] as T[]),
  );
}
