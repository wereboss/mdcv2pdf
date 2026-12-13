from setuptools import find_packages, setup

setup(
    name="mdcv2pdf",
    version="0.2.1",
    description="Offline Markdown CV and Cover Letter to PDF converter via configurable HTML templates",
    package_dir={"": "src"},
    packages=find_packages(where="src"),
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
)
