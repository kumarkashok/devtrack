import json
import os
from datetime import datetime

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from issues.models import Reporter, Issue, CriticalIssue, LowPriorityIssue

BASE_DIR      = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORTERS_FILE = os.path.join(BASE_DIR, "reporters.json")
ISSUES_FILE    = os.path.join(BASE_DIR, "issues.json")


def _read(filepath):
    with open(filepath, "r") as f:
        return json.load(f)

def _write(filepath, data):
    with open(filepath, "w") as f:
        json.dump(data, f, indent=2)

def _make_issue(data):
    priority = data.get("priority", "")
    kwargs = {
        "id":          data.get("id"),
        "title":       data.get("title", ""),
        "description": data.get("description", ""),
        "status":      data.get("status", ""),
        "priority":    priority,
        "reporter_id": data.get("reporter_id"),
        "created_at":  data.get("created_at", str(datetime.now())),
    }
    if priority == "critical":
        return CriticalIssue(**kwargs)
    elif priority == "low":
        return LowPriorityIssue(**kwargs)
    else:
        return Issue(**kwargs)


@csrf_exempt
@require_http_methods(["GET", "POST"])
def reporters(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
        except (json.JSONDecodeError, ValueError):
            return JsonResponse({"error": "Invalid JSON body"}, status=400)

        reporter = Reporter(
            id=data.get("id"),
            name=data.get("name", ""),
            email=data.get("email", ""),
            team=data.get("team", ""),
        )

        try:
            reporter.validate()
        except ValueError as e:
            return JsonResponse({"error": str(e)}, status=400)

        all_reporters = _read(REPORTERS_FILE)
        if any(r["id"] == reporter.id for r in all_reporters):
            return JsonResponse({"error": f"Reporter with id {reporter.id} already exists"}, status=409)

        all_reporters.append(reporter.to_dict())
        _write(REPORTERS_FILE, all_reporters)
        return JsonResponse(reporter.to_dict(), status=201)

    # GET
    reporter_id = request.GET.get("id")
    all_reporters = _read(REPORTERS_FILE)

    if reporter_id:
        try:
            reporter_id = int(reporter_id)
        except ValueError:
            return JsonResponse({"error": "id must be an integer"}, status=400)
        for r in all_reporters:
            if r["id"] == reporter_id:
                return JsonResponse(r, status=200)
        return JsonResponse({"error": "Reporter not found"}, status=404)

    return JsonResponse(all_reporters, safe=False, status=200)


@csrf_exempt
@require_http_methods(["GET", "POST"])
def issues(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
        except (json.JSONDecodeError, ValueError):
            return JsonResponse({"error": "Invalid JSON body"}, status=400)

        if "created_at" not in data:
            data["created_at"] = str(datetime.now())

        issue = _make_issue(data)

        try:
            issue.validate()
        except ValueError as e:
            return JsonResponse({"error": str(e)}, status=400)

        all_reporters = _read(REPORTERS_FILE)
        if not any(r["id"] == issue.reporter_id for r in all_reporters):
            return JsonResponse({"error": f"Reporter with id {issue.reporter_id} does not exist"}, status=404)

        all_issues = _read(ISSUES_FILE)
        if any(i["id"] == issue.id for i in all_issues):
            return JsonResponse({"error": f"Issue with id {issue.id} already exists"}, status=409)

        all_issues.append(issue.to_dict())
        _write(ISSUES_FILE, all_issues)

        response_data = issue.to_dict()
        response_data["message"] = issue.describe()
        return JsonResponse(response_data, status=201)

    # GET
    issue_id      = request.GET.get("id")
    status_filter = request.GET.get("status")
    all_issues    = _read(ISSUES_FILE)

    if issue_id:
        try:
            issue_id = int(issue_id)
        except ValueError:
            return JsonResponse({"error": "id must be an integer"}, status=400)
        for i in all_issues:
            if i["id"] == issue_id:
                return JsonResponse(i, status=200)
        return JsonResponse({"error": "Issue not found"}, status=404)

    if status_filter:
        valid = {"open", "in_progress", "resolved", "closed"}
        if status_filter not in valid:
            return JsonResponse({"error": f"Invalid status. Must be one of: {', '.join(sorted(valid))}"}, status=400)
        filtered = [i for i in all_issues if i["status"] == status_filter]
        return JsonResponse(filtered, safe=False, status=200)

    return JsonResponse(all_issues, safe=False, status=200)