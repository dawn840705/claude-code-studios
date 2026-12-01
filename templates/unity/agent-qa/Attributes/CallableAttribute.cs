using System;
using System.Diagnostics;

namespace AgentQa
{
    /// Marks a game method that /qa-play may invoke with a `call` step. Unmarked methods
    /// cannot be called, so a QA run cannot reach arbitrary game code.
    ///
    /// This assembly always compiles (game code refers to the attribute), but
    /// [Conditional] drops every use of it from assemblies built without AGENT_QA —
    /// release builds carry no trace of it.
    [Conditional("AGENT_QA")]
    [AttributeUsage(AttributeTargets.Method, AllowMultiple = false)]
    public sealed class CallableAttribute : Attribute
    {
    }
}
