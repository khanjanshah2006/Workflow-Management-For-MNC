from typing import Optional, List, Tuple
from uuid import UUID
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models.project import Project, ProjectAssignment
from app.models.project_manager import ProjectManager
from app.models.client import Client
from app.models.employee import Employee
from app.models.team import Team, TeamMember
from app.models.milestone import ProjectMilestone
from app.models.enums import CommonStatus


class ProjectRepository:
    """Database repository for Projects, Assignments, Teams, and Memberships."""

    @staticmethod
    def create_project(db: Session, project: Project) -> Project:
        """Add and flush a new project."""
        db.add(project)
        db.flush()
        return project

    @staticmethod
    def get_project_by_id(db: Session, project_id: int) -> Optional[Project]:
        """Fetch project by primary key."""
        return db.query(Project).filter(Project.project_id == project_id).first()

    @staticmethod
    def get_project_by_code(db: Session, project_code: str) -> Optional[Project]:
        """Fetch project by unique project code (case-insensitive)."""
        return (
            db.query(Project)
            .filter(func.lower(Project.project_code) == func.lower(project_code.strip()))
            .first()
        )

    @staticmethod
    def list_projects(
        db: Session,
        skip: int = 0,
        limit: int = 20,
        pm_id: Optional[int] = None,
        emp_id: Optional[int] = None,
    ) -> Tuple[List[Project], int]:
        """
        List projects:
        - If pm_id provided: projects managed by that PM.
        - If emp_id provided: projects where employee has an active assignment.
        - Otherwise: all projects.
        """
        query = db.query(Project)

        if pm_id is not None:
            query = query.filter(Project.pm_id == pm_id)
        elif emp_id is not None:
            query = query.join(
                ProjectAssignment, ProjectAssignment.project_id == Project.project_id
            ).filter(
                ProjectAssignment.emp_id == emp_id,
                ProjectAssignment.released_on.is_(None),
            )

        total_count = query.count()
        items = query.order_by(Project.project_id.desc()).offset(skip).limit(limit).all()
        return items, total_count

    @staticmethod
    def get_pm_by_account_id(db: Session, account_id: UUID) -> Optional[ProjectManager]:
        """Fetch ProjectManager record linked to a UserAccount UUID."""
        return (
            db.query(ProjectManager)
            .filter(ProjectManager.account_id == account_id)
            .first()
        )

    @staticmethod
    def get_pm_by_id(db: Session, pm_id: int) -> Optional[ProjectManager]:
        """Fetch ProjectManager by PM ID."""
        return db.query(ProjectManager).filter(ProjectManager.pm_id == pm_id).first()

    @staticmethod
    def get_client_by_id(db: Session, client_id: int) -> Optional[Client]:
        """Fetch Client by client ID."""
        return db.query(Client).filter(Client.client_id == client_id).first()

    @staticmethod
    def get_employee_by_id(db: Session, emp_id: int) -> Optional[Employee]:
        """Fetch Employee by emp_id."""
        return db.query(Employee).filter(Employee.emp_id == emp_id).first()

    @staticmethod
    def create_assignment(db: Session, assignment: ProjectAssignment) -> ProjectAssignment:
        """Add and flush a project assignment."""
        db.add(assignment)
        db.flush()
        return assignment

    @staticmethod
    def get_active_assignment(
        db: Session, project_id: int, emp_id: int
    ) -> Optional[ProjectAssignment]:
        """Check if employee is actively assigned to project (released_on IS NULL)."""
        return (
            db.query(ProjectAssignment)
            .filter(
                ProjectAssignment.project_id == project_id,
                ProjectAssignment.emp_id == emp_id,
                ProjectAssignment.released_on.is_(None),
            )
            .first()
        )

    @staticmethod
    def list_project_assignments(
        db: Session, project_id: int, include_released: bool = False
    ) -> List[ProjectAssignment]:
        """List assignments for a project (active only by default)."""
        query = db.query(ProjectAssignment).filter(ProjectAssignment.project_id == project_id)
        if not include_released:
            query = query.filter(ProjectAssignment.released_on.is_(None))
        return query.order_by(ProjectAssignment.assignment_id.asc()).all()

    @staticmethod
    def release_assignment(
        db: Session, assignment: ProjectAssignment, release_date: date
    ) -> ProjectAssignment:
        """Mark an active project assignment as released."""
        assignment.released_on = release_date
        db.flush()
        return assignment

    @staticmethod
    def create_team(db: Session, team: Team) -> Team:
        """Add and flush a team."""
        db.add(team)
        db.flush()
        return team

    @staticmethod
    def get_team_by_id(db: Session, team_id: int) -> Optional[Team]:
        """Fetch team by ID."""
        return db.query(Team).filter(Team.team_id == team_id).first()

    @staticmethod
    def list_project_teams(db: Session, project_id: int) -> List[Team]:
        """List all teams associated with a project."""
        return (
            db.query(Team)
            .filter(Team.project_id == project_id)
            .order_by(Team.team_id.asc())
            .all()
        )

    @staticmethod
    def add_team_member(db: Session, member: TeamMember) -> TeamMember:
        """Add and flush a team member."""
        db.add(member)
        db.flush()
        return member

    @staticmethod
    def get_team_member(db: Session, team_id: int, emp_id: int) -> Optional[TeamMember]:
        """Check if an employee is already in a team."""
        return (
            db.query(TeamMember)
            .filter(TeamMember.team_id == team_id, TeamMember.emp_id == emp_id)
            .first()
        )

    @staticmethod
    def remove_team_member(db: Session, team_id: int, emp_id: int) -> int:
        """Remove an employee from a project team. Returns deleted row count."""
        deleted = (
            db.query(TeamMember)
            .filter(TeamMember.team_id == team_id, TeamMember.emp_id == emp_id)
            .delete(synchronize_session=False)
        )
        db.flush()
        return deleted

    @staticmethod
    def list_team_members(db: Session, team_id: int) -> List[TeamMember]:
        """List members of a specific team."""
        return (
            db.query(TeamMember)
            .filter(TeamMember.team_id == team_id)
            .order_by(TeamMember.team_member_id.asc())
            .all()
        )

    # ------------------------------------------
    # Milestone Repository Operations (US-08)
    # ------------------------------------------

    @staticmethod
    def create_milestone(db: Session, milestone: ProjectMilestone) -> ProjectMilestone:
        """Add and flush a milestone."""
        db.add(milestone)
        db.flush()
        return milestone

    @staticmethod
    def get_milestone_by_id(db: Session, milestone_id: int) -> Optional[ProjectMilestone]:
        """Fetch milestone by primary key ID."""
        return (
            db.query(ProjectMilestone)
            .filter(ProjectMilestone.id == milestone_id)
            .first()
        )

    @staticmethod
    def list_milestones(
        db: Session, project_id: int, include_deleted: bool = False
    ) -> List[ProjectMilestone]:
        """List milestones in a project ordered by target_date ASC, id ASC."""
        query = db.query(ProjectMilestone).filter(
            ProjectMilestone.project_id == project_id
        )
        if not include_deleted:
            query = query.filter(ProjectMilestone.is_deleted.is_(False))
        return query.order_by(
            ProjectMilestone.target_date.asc(), ProjectMilestone.id.asc()
        ).all()

    @staticmethod
    def delete_milestone(
        db: Session, milestone: ProjectMilestone, soft: bool = True
    ) -> None:
        """Soft delete (flag is_deleted=True) or hard delete milestone."""
        if soft:
            milestone.is_deleted = True
        else:
            db.delete(milestone)
        db.flush()

    @staticmethod
    def get_eligible_employees(db: Session, project_id: int) -> List[Employee]:
        """
        Query all ACTIVE employees who are not actively assigned to the given project_id (US-39).
        Excludes employees with active project_assignment (released_on IS NULL).
        """
        assigned_emp_query = (
            db.query(ProjectAssignment.emp_id)
            .filter(
                ProjectAssignment.project_id == project_id,
                ProjectAssignment.released_on.is_(None),
            )
        )

        return (
            db.query(Employee)
            .filter(
                Employee.status == CommonStatus.ACTIVE,
                ~Employee.emp_id.in_(assigned_emp_query),
            )
            .order_by(Employee.emp_id.asc())
            .all()
        )


