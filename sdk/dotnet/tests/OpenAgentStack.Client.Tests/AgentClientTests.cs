using System.Net;
using System.Text;
using OpenAgentStack;
using Xunit;

namespace OpenAgentStack.Client.Tests;

public class AgentClientTests
{
    [Fact]
    public async Task ChatAsync_ReadsSnakeCasePayload()
    {
        var handler = new StubHandler();
        using var http = new HttpClient(handler) { BaseAddress = new Uri("http://agents.local/") };
        using var client = new AgentClient("http://agents.local", http);

        var reply = await client.ChatAsync("hello", agent: "coordinator");

        Assert.Equal("coordinator", reply.Agent);
        Assert.Equal("hi from the stack", reply.Content);
        Assert.Equal("session-1", reply.SessionId);
        Assert.Contains("\"message\":\"hello\"", handler.LastBody);
    }

    private sealed class StubHandler : HttpMessageHandler
    {
        public string LastBody { get; private set; } = "";

        protected override async Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request,
            CancellationToken cancellationToken)
        {
            LastBody = request.Content is null
                ? ""
                : await request.Content.ReadAsStringAsync(cancellationToken);
            var json = """
                {"session_id":"session-1","agent":"coordinator","content":"hi from the stack"}
                """;
            return new HttpResponseMessage(HttpStatusCode.OK)
            {
                Content = new StringContent(json, Encoding.UTF8, "application/json"),
            };
        }
    }
}
