import ast
import astor
import os
from pathlib import Path
from typing import Optional
import typer
from typing_extensions import Annotated

app = typer.Typer(help="Refactor f-string logs to standard logging format.")

class LogVisitor(ast.NodeTransformer):
    def visit_Call(self, node):
        if (isinstance(node.func, ast.Attribute) and
            isinstance(node.func.value, ast.Name) and
            node.func.value.id == 'logger'):

            if node.args and isinstance(node.args[0], ast.JoinedStr):
                fstring = node.args[0]
                new_template, new_args = "", []
                for part in fstring.values:
                    if isinstance(part, ast.Constant):
                        new_template += str(part.value).replace("%", "%%")
                    elif isinstance(part, ast.FormattedValue):
                        new_template += "%s"
                        new_args.append(part.value)
                node.args = [ast.Constant(value=new_template)] + new_args + node.args[1:]
        return self.generic_visit(node)

@app.command()
def main(
    file: Annotated[Optional[Path], typer.Option("--file", "-f", help="Specific file to process")] = None,
    recursive: Annotated[bool, typer.Option("--recursive", "-r", help="Search directories recursively")] = False,
    quiet: Annotated[bool, typer.Option("--quiet", "-q", help="Suppress all output")] = False,
    verbose: Annotated[int, typer.Option("--verbose", "-v", count=True, help="Verbosity level (-v or -vv)")] = 0,
):
    path_to_process = file if file else Path(".")

    files_to_fix = []
    if path_to_process.is_file():
        files_to_fix.append(path_to_process)
    else:
        pattern = "**/*.py" if recursive else "*.py"
        files_to_fix.extend(path_to_process.glob(pattern))

    for py_file in files_to_fix:
        if py_file.name == "main.py": continue

        if verbose > 0:
            typer.echo(f"Processing: {py_file}")

        try:
            source = py_file.read_text()
            tree = ast.parse(source)
            new_tree = LogVisitor().visit(tree)
            new_source = astor.to_source(new_tree)

            if source != new_source:
                py_file.write_text(new_source)
                if not quiet:
                    typer.echo(f"Fixed: {py_file}")
            elif verbose > 1:
                typer.echo(f"No changes needed for {py_file}")

        except Exception as e:
            if not quiet:
                typer.secho(f"Error parsing {py_file}: {e}", fg=typer.colors.RED)

if __name__ == "__main__":
    app()
