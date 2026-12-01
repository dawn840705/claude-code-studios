using System;
using System.Diagnostics;

namespace AgentQa
{
    /// Marks a game method that the `call` step may invoke. Nothing else is callable:
    /// an agent that could run any public method could quietly edit the game it judges.
    ///
    /// This assembly has no define constraint so game code compiles without AGENT_QA.
    /// [Conditional] drops every use of the attribute from builds without the define,
    /// so a release build ships this empty type and no marked methods.
    [AttributeUsage(AttributeTargets.Method, AllowMultiple = false, Inherited = true)]
    [Conditional("AGENT_QA")]
    public sealed class CallableAttribute : Attribute
    {
    }
}
