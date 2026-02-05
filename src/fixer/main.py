import libcst as cst
from pathlib import Path
from typing import Optional, List
import typer
from typing_extensions import Annotated

app = typer.Typer(help="Refactor f-string logs to standard logging format while preserving comments.")

class LogTransformer(cst.CSTTransformer):
    def leave_Call(self, original_node: cst.Call, updated_node: cst.Call) -> cst.Call:
        # Check if it's a logger.[method] call
        if (isinstance(updated_node.func, cst.Attribute) and
            isinstance(updated_node.func.value, cst.Name) and
            updated_node.func.value.value == "logger"):

            # Check if first argument is an f-string
            if updated_node.args and isinstance(updated_node.args[0].value, cst.FormattedString):
                fstring = updated_node.args[0].value
                new_template = ""
                new_args = []

                for part in fstring.parts:
                    if isinstance(part, cst.FormattedStringText):
                        new_template += part.value.replace("%", "%%")
                    elif isinstance(part, cst.FormattedStringExpression):
                        new_template += "%s"
                        # Create a new Arg node for the expression
                        new_args.append(cst.Arg(value=part.expression))

                # Reconstruct the arguments: [TemplateString, expr1, expr2, ...original_remaining_args]
                new_call_args = [
                    cst.Arg(value=cst.SimpleString(f'"{new_template}"'))
                ] + new_args + list(updated_node.args[1:])

                return updated_node.with_changes(args=new_call_args)

        return updated_node

@app.command()
def main(
    file: Annotated[Optional[Path], typer.Option("--file", "-f")] = None,
    recursive: Annotated[bool, typer.Option("--recursive", "-r")] = False,
    quiet: Annotated[bool, typer.Option("--quiet", "-q")] = False,
    verbose: Annotated[int, typer.Option("--verbose", "-v", count=True)] = 0,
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

        try:
            source_code = py_file.read_text()
            source_tree = cst.parse_module(source_code)
            wrapper = cst.MetadataWrapper(source_tree)
            transformer = LogTransformer()

            modified_tree = source_tree.visit(transformer)

            if source_code != modified_tree.code:
                py_file.write_text(modified_tree.code)
                if not quiet:
                    typer.echo(f"Fixed (comments preserved): {py_file}")
            elif verbose > 1:
                typer.echo(f"No changes: {py_file}")

        except Exception as e:
            if not quiet:
                typer.secho(f"Error in {py_file}: {e}", fg="red")

if __name__ == "__main__":
    app()
