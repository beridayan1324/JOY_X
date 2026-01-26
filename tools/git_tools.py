"""
Git Tool with repository whitelisting
"""
from pathlib import Path
from typing import Dict, Any
import git
from git.exc import GitCommandError, InvalidGitRepositoryError


class GitTool:
    """Secure git operations with whitelisted repositories"""
    
    def __init__(self, permissions: Dict[str, Any]):
        self.allowed_git_repos = [
            Path(r).resolve() for r in permissions.get("allowed_git_repos", [])
        ]
    
    def _validate_repo(self, repo_path: str) -> Path:
        """Validate that repo is in allowed list"""
        resolved_path = Path(repo_path).resolve()
        
        # Check if path is in allowed repos
        if resolved_path not in self.allowed_git_repos:
            # Also check if it's a subdirectory of an allowed repo
            for allowed_repo in self.allowed_git_repos:
                try:
                    resolved_path.relative_to(allowed_repo)
                    return allowed_repo
                except ValueError:
                    continue
            
            raise PermissionError(
                f"Access denied: {repo_path} is not an allowed git repository. "
                f"Allowed: {[str(r) for r in self.allowed_git_repos]}"
            )
        
        return resolved_path
    
    def _get_repo(self, repo_path: str) -> git.Repo:
        """Get validated git repository"""
        validated_path = self._validate_repo(repo_path)
        
        try:
            repo = git.Repo(validated_path)
            return repo
        except InvalidGitRepositoryError:
            raise ValueError(f"Not a git repository: {repo_path}")
    
    def git_status(self, repo_path: str) -> Dict[str, Any]:
        """
        Get git repository status
        
        Args:
            repo_path: Path to git repository
            
        Returns:
            dict with success, branch, modified files, untracked files
        """
        try:
            repo = self._get_repo(repo_path)
            
            # Get current branch
            try:
                branch = repo.active_branch.name
            except TypeError:
                branch = "detached HEAD"
            
            # Get modified files
            modified = [item.a_path for item in repo.index.diff(None)]
            
            # Get staged files
            staged = [item.a_path for item in repo.index.diff("HEAD")]
            
            # Get untracked files
            untracked = repo.untracked_files
            
            return {
                "success": True,
                "repo_path": str(repo.working_dir),
                "branch": branch,
                "modified": modified,
                "staged": staged,
                "untracked": untracked,
                "is_dirty": repo.is_dirty()
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }
    
    def git_commit(self, repo_path: str, message: str) -> Dict[str, Any]:
        """
        Commit staged changes
        
        Args:
            repo_path: Path to git repository
            message: Commit message
            
        Returns:
            dict with success, commit hash, message
        """
        try:
            repo = self._get_repo(repo_path)
            
            if not repo.is_dirty():
                return {
                    "success": False,
                    "error": "Nothing to commit (working tree clean)"
                }
            
            # Stage all changes
            repo.git.add(A=True)
            
            # Commit
            commit = repo.index.commit(message)
            
            return {
                "success": True,
                "repo_path": str(repo.working_dir),
                "commit_hash": commit.hexsha,
                "message": message,
                "author": str(commit.author),
                "timestamp": commit.committed_datetime.isoformat()
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }
    
    def git_push(self, repo_path: str, confirmed: bool = False) -> Dict[str, Any]:
        """
        Push commits to remote
        
        Args:
            repo_path: Path to git repository
            confirmed: MUST be True to execute push
            
        Returns:
            dict with success, remote, branch
        """
        try:
            if not confirmed:
                return {
                    "success": False,
                    "error": "Push operation requires confirmed=True for safety"
                }
            
            repo = self._get_repo(repo_path)
            
            # Get current branch
            try:
                branch = repo.active_branch
            except TypeError:
                return {
                    "success": False,
                    "error": "Cannot push from detached HEAD"
                }
            
            # Get remote
            if not repo.remotes:
                return {
                    "success": False,
                    "error": "No remote configured"
                }
            
            origin = repo.remotes.origin
            
            # Push
            push_info = origin.push(branch.name)
            
            return {
                "success": True,
                "repo_path": str(repo.working_dir),
                "remote": origin.name,
                "branch": branch.name,
                "push_info": [str(info) for info in push_info]
            }
            
        except GitCommandError as e:
            return {
                "success": False,
                "error": f"Git push failed: {str(e)}"
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }