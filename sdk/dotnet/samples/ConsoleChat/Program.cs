using OpenAgentStack;

var baseUrl = args.Length > 0 ? args[0] : "http://127.0.0.1:8787";
using var client = new AgentClient(baseUrl);

var health = await client.GetHealthAsync();
Console.WriteLine($"Connected to {health.PrimaryAgent} using {health.Model} ({health.Status})");
Console.WriteLine("Type a message, or /quit to exit.");

string? sessionId = null;
while (true)
{
    Console.Write("you> ");
    var line = Console.ReadLine();
    if (string.IsNullOrWhiteSpace(line) || line is "/quit" or "/exit")
    {
        break;
    }

    var reply = await client.ChatAsync(line, sessionId: sessionId);
    sessionId = reply.SessionId;
    Console.WriteLine($"{reply.Agent}> {reply.Content}");
}
