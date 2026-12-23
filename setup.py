from pathlib import Path
import shutil

from setuptools import find_packages, setup
from setuptools.command.build_py import build_py as _build_py


class BuildPyWithTemplates(_build_py):
    """Bundle repo-root templates/ inside mdcv2pdf/templates/ for standalone wheel installs."""

    def run(self) -> None:
        super().run()
        repo_templates = Path(__file__).resolve().parent / "templates"
        if not repo_templates.is_dir():
            return
        dest_templates = Path(self.build_lib) / "mdcv2pdf" / "templates"
        if dest_templates.exists():
            shutil.rmtree(dest_templates)
        shutil.copytree(repo_templates, dest_templates)


setup(
    name="mdcv2pdf",
    version="0.2.2",
    description="Offline Markdown CV and Cover Letter to PDF converter via configurable HTML templates",
    package_dir={"": "src"},
    packages=find_packages(where="src"),
    include_package_data=True,
    python_requires=">=3.10",
    install_requires=[
        "Jinja2==3.1.6",
        "MarkupSafe==3.0.4",
        "PyYAML==6.0.4",
        "PyMuPDF==1.28.2",
    ],
    entry_points={
        "console_scripts": [
            "cv2pdf=mdcv2pdf.cli:main",
        ],
    },
    cmdclass={"build_py": BuildPyWithTemplates},
)
