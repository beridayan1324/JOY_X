import subprocess
from pathlib import Path
from typing import Dict, Any, List

class GitTool:
    def __init__(self, permissions: Dict[str, Any]):
        self.permissions = permissions
        # Pre-resolve allowed paths for faster security checks
        self.allowed_repos = [Path(p).resolve() for p in permissions.get("allowed_git_repos", [])]
        self.allowed_bases = [Path(p).resolve() for p in permissions.get("allowed_base_dirs", [])]

    def _validate_path(self, path: str) -> Path:
        """
        Security Guard: Ensures the AI doesn't touch anything outside 
        your approved folders.
        """
        target_path = Path(path).resolve()
        
        # Check if path is in allowed_git_repos OR inside an allowed_base_dir
        is_allowed = any(str(target_path).startswith(str(base)) for base in self.allowed_bases) or \
                     any(str(target_path) == str(repo) for repo in self.allowed_repos)
        
        if not is_allowed:
            raise PermissionError(f"Access denied: {path} is not in authorized directories.")
        
        return target_path

    def _run_git(self, args: List[str], cwd: Path) -> Dict[str, Any]:
        """Helper to run git commands and capture output."""
        try:
            result = subprocess.run(
                ["git"] + args,
                cwd=str(cwd),
                capture_output=True,
                text=True,
                check=True
            )
            return {"success": True, "output": result.stdout.strip()}
        except subprocess.CalledProcessError as e:
            return {"success": False, "error": e.stderr.strip() or e.stdout.strip()}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def git_init(self, repo_path: str) -> Dict[str, Any]:
        """Initializes a new Git repository."""
        path = self._validate_path(repo_path)
        if (path / ".git").exists():
            return {"success": False, "error": "Repository already exists."}
        
        path.mkdir(parents=True, exist_ok=True)
        return self._run_git(["init"], path)

    def git_status(self, repo_path: str) -> Dict[str, Any]:
        """Checks the current status of the repository."""
        path = self._validate_path(repo_path)
        return self._run_git(["status"], path)

    def git_add(self, repo_path: str, files: List[str] = None) -> Dict[str, Any]:
        """Stages files for commit. Defaults to all files if 'files' is None."""
        path = self._validate_path(repo_path)
        target_files = files if files else ["."]
        return self._run_git(["add"] + target_files, path)

    def git_commit(self, repo_path: str, message: str) -> Dict[str, Any]:
        """Commits staged changes."""
        path = self._validate_path(repo_path)
        if not message:
            return {"success": False, "error": "Commit message is required."}
        return self._run_git(["commit", "-m", message], path)

    def git_pull(self, repo_path: str, remote: str = "origin", branch: str = "main") -> Dict[str, Any]:
        """Pulls changes from a remote."""
        path = self._validate_path(repo_path)
        return self._run_git(["pull", remote, branch], path)

    def git_push(self, repo_path: str, remote: str = "origin", branch: str = "main", confirmed: bool = False) -> Dict[str, Any]:
        """Pushes changes to a remote. Requires explicit confirmation."""
        if not confirmed:
            return {"success": False, "error": "Push requires 'confirmed': true argument."}
        path = self._validate_path(repo_path)
        return self._run_git(["push", remote, branch], path)