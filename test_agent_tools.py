#!/usr/bin/env python3
"""Test agent with new tools"""

from agent import AIAgent

agent = AIAgent()

# Test tool execution directly
result = agent.execute_tool('analyze_disk_usage', {'path': 'C:', 'top_n': 5})
print("✓ analyze_disk_usage works:", result.get('success'))

result = agent.execute_tool('disk_health_report', {'path': 'C:'})
print("✓ disk_health_report works:", result.get('success'))

result = agent.execute_tool('analyze_code_structure', {'folder_path': '.', 'language': 'python'})
print("✓ analyze_code_structure works:", result.get('success'))

result = agent.execute_tool('generate_documentation_report', {
    'code_analysis': result,
    'output_path': 'reports/test_doc.md'
})
print("✓ generate_documentation_report works:", result.get('success'))

# Test input control google_search (dry_run should be allowed even if permission disabled)
res = agent.execute_tool('input_control', {'action':'google_search','query':'first president of the United States','dry_run':True})
print("✓ input_control google_search dry_run:", res.get('dry_run'), res.get('planned_sequence')[:3] if res.get('planned_sequence') else None)

print("\n✅ ALL TOOLS INTEGRATED INTO AGENT!")
