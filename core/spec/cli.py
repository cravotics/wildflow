"""
CLI tool for validating WildFlow specs.
"""

import sys
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.syntax import Syntax

from .utils import load_spec_from_file, get_spec_summary, validate_references
from .parser import SpecParser

app = typer.Typer(help="WildFlow Spec Validation CLI")
console = Console()


@app.command()
def validate(
    spec_file: str = typer.Argument(..., help="Path to the YAML spec file"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show detailed output"),
    summary: bool = typer.Option(False, "--summary", "-s", help="Show spec summary")
):
    """Validate a WildFlow YAML specification."""
    
    console.print(f"[bold blue]Validating spec:[/bold blue] {spec_file}")
    
    # Load and validate the spec
    result = load_spec_from_file(spec_file)
    
    if not result.is_valid:
        console.print("[bold red]❌ Validation failed![/bold red]")
        console.print("\n[bold red]Errors:[/bold red]")
        for error in result.errors:
            console.print(f"  • {error}")
        sys.exit(1)
    
    console.print("[bold green]✅ Spec is valid![/bold green]")
    
    # Check for reference validation
    if result.spec:
        ref_errors = validate_references(result.spec)
        if ref_errors:
            console.print("\n[bold yellow]⚠️  Reference warnings:[/bold yellow]")
            for error in ref_errors:
                console.print(f"  • {error}")
        
        # Check for LLM steps without schemas
        parser = SpecParser()
        missing_schemas = parser.get_llm_steps_without_schema(result.spec)
        if missing_schemas:
            console.print("\n[bold yellow]⚠️  LLM steps without schemas:[/bold yellow]")
            for step_id in missing_schemas:
                console.print(f"  • {step_id}")
            console.print("  [dim]These steps will need auto-generated schemas[/dim]")
    
    # Show summary if requested
    if summary and result.spec:
        show_spec_summary(result.spec)
    
    # Show verbose details if requested
    if verbose and result.spec:
        show_spec_details(result.spec)


def show_spec_summary(spec):
    """Display a summary of the spec."""
    summary = get_spec_summary(spec)
    
    # Create summary table
    table = Table(title="Spec Summary", show_header=True, header_style="bold magenta")
    table.add_column("Property", style="cyan")
    table.add_column("Value", style="green")
    
    table.add_row("Version", summary["version"])
    table.add_row("Project", summary["project_name"])
    table.add_row("Owners", ", ".join(summary["owners"]))
    table.add_row("Budget (tokens)", str(summary["budget"]["tokens"]))
    table.add_row("Budget (dollars)", f"${summary['budget']['dollars']}")
    
    if summary["models"]["default"]:
        table.add_row("Default Model", summary["models"]["default"])
    
    if summary["storage"]["provider"]:
        table.add_row("Storage", f"{summary['storage']['provider']} ({summary['storage']['bucket']})")
    
    table.add_row("Inputs", str(summary["counts"]["inputs"]))
    table.add_row("Steps", str(summary["counts"]["steps"]))
    table.add_row("  - LLM steps", str(summary["counts"]["llm_steps"]))
    table.add_row("  - Python steps", str(summary["counts"]["python_steps"]))
    table.add_row("  - MCP steps", str(summary["counts"]["mcp_steps"]))
    table.add_row("Artifacts", str(summary["counts"]["artifacts"]))
    
    if summary["approval_required"]:
        table.add_row("Approval Required", ", ".join(summary["approval_required"]))
    
    console.print("\n")
    console.print(table)


def show_spec_details(spec):
    """Display detailed spec information."""
    console.print("\n[bold blue]Detailed Spec Information:[/bold blue]")
    
    # Show steps
    if spec.steps:
        steps_table = Table(title="Steps", show_header=True, header_style="bold magenta")
        steps_table.add_column("ID", style="cyan")
        steps_table.add_column("Uses", style="green")
        steps_table.add_column("Schema", style="yellow")
        steps_table.add_column("Invariants", style="red")
        steps_table.add_column("Approvals", style="blue")
        
        for step in spec.steps:
            schema_val = step.schema_ or "-"
            invariants_val = str(len(step.invariants)) if step.invariants else "-"
            approvals_val = "Yes" if step.approvals.get("require") else "-"
            
            steps_table.add_row(
                step.id,
                step.uses,
                schema_val,
                invariants_val,
                approvals_val
            )
        
        console.print(steps_table)
    
    # Show inputs
    if spec.inputs:
        inputs_table = Table(title="Inputs", show_header=True, header_style="bold magenta")
        inputs_table.add_column("ID", style="cyan")
        inputs_table.add_column("Type", style="green")
        inputs_table.add_column("Source", style="yellow")
        
        for inp in spec.inputs:
            if inp.type.value == "http":
                source = str(inp.uri)
            elif inp.type.value == "github_file":
                source = f"{inp.repo}/{inp.path}"
            elif inp.type.value == "inline":
                source = f"inline ({len(inp.content or '')} chars)"
            else:
                source = inp.path or "-"
            
            inputs_table.add_row(inp.id, inp.type.value, source)
        
        console.print(inputs_table)
    
    # Show artifacts
    if spec.artifacts:
        artifacts_table = Table(title="Artifacts", show_header=True, header_style="bold magenta")
        artifacts_table.add_column("ID", style="cyan")
        artifacts_table.add_column("Source", style="green")
        
        for artifact in spec.artifacts:
            artifacts_table.add_row(artifact.id, artifact.from_)
        
        console.print(artifacts_table)


@app.command()
def example():
    """Show an example WildFlow spec."""
    
    example_spec = '''version: "0.2"

project:
  name: "example-workflow"
  owners: ["user@example.com"]
  budget:
    tokens: 10000
    dollars: 1.0

models:
  default_model: "gpt-4o-mini"

steps:
  - id: "summarize"
    uses: "llm:summarize"
    schema: "SummaryOut"
    with:
      text: "Your input text here"
      
  - id: "send_email"
    uses: "mcp:gmail.send"
    with:
      to: "recipient@example.com"
      subject: "Summary Report"
      body: "${steps.summarize.text}"

artifacts:
  - id: "summary"
    from: "${steps.summarize.output}"
'''
    
    syntax = Syntax(example_spec, "yaml", theme="monokai", line_numbers=True)
    panel = Panel(syntax, title="Example WildFlow Spec", border_style="blue")
    console.print(panel)


if __name__ == "__main__":
    app()