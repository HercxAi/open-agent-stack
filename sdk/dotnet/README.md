# .NET client

`OpenAgentStack.Client` talks to a running Open Agent Stack HTTP server. The
Python runtime still owns models, tools, memory, and approvals. This SDK is for
C# apps that want to host a chat loop or call the coordinator from an existing
service.

## Run the sample

```bash
# terminal 1
oas serve

# terminal 2
dotnet run --project sdk/dotnet/samples/ConsoleChat -- http://127.0.0.1:8787
```

## Use the client

```csharp
using OpenAgentStack;

using var client = new AgentClient("http://127.0.0.1:8787");
var reply = await client.ChatAsync("Remember that I prefer short answers.");
Console.WriteLine(reply.Content);
```
