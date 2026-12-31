using System.Net.Http.Json;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace OpenAgentStack;

public sealed class AgentClient : IDisposable
{
    private readonly HttpClient _http;
    private readonly bool _ownsHttp;
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNameCaseInsensitive = true,
        PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower,
        DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull,
    };

    public AgentClient(string baseUrl, HttpClient? httpClient = null)
    {
        _ownsHttp = httpClient is null;
        _http = httpClient ?? new HttpClient();
        _http.BaseAddress = new Uri(baseUrl.TrimEnd('/') + "/");
    }

    public async Task<HealthResponse> GetHealthAsync(CancellationToken cancellationToken = default)
    {
        var response = await _http.GetAsync("health", cancellationToken).ConfigureAwait(false);
        response.EnsureSuccessStatusCode();
        return (await response.Content.ReadFromJsonAsync<HealthResponse>(JsonOptions, cancellationToken)
            .ConfigureAwait(false))!;
    }

    public async Task<ChatResponse> ChatAsync(
        string message,
        string? agent = null,
        string? sessionId = null,
        CancellationToken cancellationToken = default)
    {
        var payload = new ChatRequest(message, agent, sessionId);
        var response = await _http.PostAsJsonAsync("chat", payload, JsonOptions, cancellationToken)
            .ConfigureAwait(false);
        response.EnsureSuccessStatusCode();
        return (await response.Content.ReadFromJsonAsync<ChatResponse>(JsonOptions, cancellationToken)
            .ConfigureAwait(false))!;
    }

    public void Dispose()
    {
        if (_ownsHttp)
        {
            _http.Dispose();
        }
    }
}

public sealed record ChatRequest(
    string Message,
    string? Agent,
    string? SessionId);

public sealed record ChatResponse(
    string SessionId,
    string Agent,
    string Content);

public sealed record HealthResponse(
    string Status,
    string Model,
    string BaseUrl,
    string PrimaryAgent);
