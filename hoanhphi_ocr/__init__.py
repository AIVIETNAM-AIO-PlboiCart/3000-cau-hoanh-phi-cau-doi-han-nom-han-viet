"""NB1–NB6: layout, OCR raw, voting/review, dóng hàng, đóng gói, gộp nhóm. Import nhẹ (không nạp Paddle/torch)."""
from .pipeline import Project, prepare, run_local, make_kaggle_zip, report, show_debug
from .import_results import import_kaggle_results
from .voting import vote_section, coverage, print_coverage
from .review import write_review, read_review
from .export import build_rows, build_pair_rows, write_parallel
from .dich_am import check_tool, run_tool, annotate
from .ppocrlabel import build_labels
from .submit import build_submit_zip
from .merge import merge_submissions, print_merge

__all__ = ["Project", "prepare", "run_local", "make_kaggle_zip", "report", "show_debug", "import_kaggle_results",
           "vote_section", "coverage", "print_coverage", "write_review", "read_review", "build_rows", "build_pair_rows", "write_parallel",
           "check_tool", "run_tool", "annotate", "build_labels", "build_submit_zip", "merge_submissions", "print_merge"]
