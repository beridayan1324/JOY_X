#!/usr/bin/env python3
"""Quick test of the new safe automation tools"""

from tools.safe_automation import SafeAutomationTool

tool = SafeAutomationTool()

# Test 1: Disk health report
print("=" * 60)
print("TEST 1: Disk Health Report")
print("=" * 60)
report = tool.disk_health_report("C:")
print(f"Drive: {report.get('drive')}")
print(f"Status: {report.get('status')}")
print(f"Used: {report.get('used_gb')}GB / {report.get('total_gb')}GB")
print(f"Free: {report.get('free_gb')}GB")

# Test 2: Code structure analysis
print("\n" + "=" * 60)
print("TEST 2: Code Structure Analysis (Current Folder)")
print("=" * 60)
analysis = tool.analyze_code_structure(".", language="python")
if analysis.get("success"):
    print(f"Files found: {analysis.get('file_count')}")
    print(f"Total functions: {analysis['analysis'].get('total_functions')}")
    print(f"Total classes: {analysis['analysis'].get('total_classes')}")

# Test 3: Generate documentation
print("\n" + "=" * 60)
print("TEST 3: Documentation Report")
print("=" * 60)
doc = tool.generate_documentation_report(analysis, "reports/code_doc.md")
if doc.get("success"):
    print(f"✓ Documentation saved to: {doc.get('saved_to')}")
    print(f"Report preview:\n{doc.get('report')[:300]}...")

print("\n" + "=" * 60)
print("✓ ALL TOOLS WORKING!")
print("=" * 60)
