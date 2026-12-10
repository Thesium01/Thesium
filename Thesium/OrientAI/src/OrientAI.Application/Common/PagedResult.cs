namespace OrientAI.Application.Common;

public record PagedRequest(int Page = 1, int PageSize = 25, string? Search = null, string? SortBy = null, bool SortDesc = false)
{
    public int Skip => Math.Max(0, (Math.Max(1, Page) - 1) * Math.Clamp(PageSize, 1, 100));
    public int Take => Math.Clamp(PageSize, 1, 100);
}

public record PagedResult<T>(IReadOnlyList<T> Items, int Total, int Page, int PageSize)
{
    public int TotalPages => PageSize <= 0 ? 0 : (int)Math.Ceiling(Total / (double)PageSize);
}
