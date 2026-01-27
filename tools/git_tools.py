"""
Git Tool with repository whitelisting - UPGRADED
"""
from pathlib import Path
from typing import Dict, Any
import git
from git.exc import GitCommandError

class GitTool:
    def __init__(self, permissions: Dict[str, Any]):
        self.allowed_git_repos = [
            Path(r).resolve() for r in permissions.get("allowed_git_repos", [])
        ]
    
    def _get_repo(self, repo_path: str) -> git.Repo:
        resolved = Path(repo_path).resolve()
        # Simple security check: must be inside an allowed repo path
        is_allowed = False
        for allowed in self.allowed_git_repos:
            if str(resolved).startswith(str(allowed)):
                is_allowed = True
                break
        
        if not is_allowed:
            raise PermissionError(f"Repo path {repo_path} not allowed")
            
        return git.Repo(resolved)

    def git_status(self, repo_path: str) -> Dict[str, Any]:
        try:
            repo = self._get_repo(repo_path)
            return {
                "success": True,
                "active_branch": repo.active_branch.name,
                "is_dirty": repo.is_dirty(),
                "untracked_files": repo.untracked_files
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def git_diff(self, repo_path: str) -> Dict[str, Any]:
        """Show changes that are staged or unstaged"""
        try:
            repo = self._get_repo(repo_path)
            # Diff of unstaged changes
            diff = repo.git.diff()
            return {"success": True, "diff": diff or "No changes"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def git_pull(self, repo_path: str) -> Dict[str, Any]:
        """Pull latest changes"""
        try:
            repo = self._get_repo(repo_path)
            origin = repo.remotes.origin
            info = origin.pull()
            return {"success": True, "info": [str(i) for i in info]}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def git_commit(self, repo_path: str, message: str) -> Dict[str, Any]:
        try:
            repo = self._get_repo(repo_path)
            repo.git.add('--all')
            repo.index.commit(message)
            return {"success": True, "message": message}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def git_push(self, repo_path: str, confirmed: bool = False) -> Dict[str, Any]:
        if not confirmed:
            return {"success": False, "error": "Push requires confirmed=True"}
        try:
            repo = self._get_repo(repo_path)
            origin = repo.remotes.origin
            origin.push()
            return {"success": True, "status": "pushed"}
        except Exception as e:
            return {"success": False, "error": str(e)}