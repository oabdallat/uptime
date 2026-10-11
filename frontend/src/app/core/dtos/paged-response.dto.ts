export interface PagedResponse<T> {
  data: T[];
  totalCount: number;
  pageNo: number;
  pageSize: number;
}
