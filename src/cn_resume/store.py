"""One local file per profile. A revision is append-only."""

import json
import re
import sqlite3
import uuid
from datetime import datetime, timezone

from platformdirs import user_data_path

from .files import digest


def directory():
    return user_data_path("cn-resume", appauthor=False)


def now():
    return datetime.now(timezone.utc).isoformat()


def uid():
    return uuid.uuid4().hex


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def validate(name):
    if not re.fullmatch(r"[\w-]{1,64}", name):
        raise ValueError("名称只允许汉字、字母、数字、下划线和连字符")
    return name


def database(profile):
    return directory() / (validate(profile) + ".sqlite")


def render(doc):
    def replace(m):
        return doc["refs"][m[1]]["value"]

    text = re.sub(r"\{\{([\w-]+)\}\}", replace, doc["template"])
    if "{{" in text or "}}" in text:
        raise ValueError("无效占位符")
    return text


class Store:
    def __init__(self, profile=None):
        self.profile = profile
        self.sources: dict = {}
        if profile:
            directory().mkdir(mode=0o700, parents=True, exist_ok=True)
        self.db = sqlite3.connect(
            database(profile) if profile else ":memory:", check_same_thread=False
        )
        if profile:
            database(profile).chmod(0o600)
        if self.db.execute("pragma user_version").fetchone()[0] > 1:
            raise ValueError("数据库版本过高")
        self.db.executescript("""
        create table if not exists history(kind text,name text,rev integer,payload text,primary key(kind,name,rev));
        create table if not exists pending(id text primary key,body text,approved int default 0,result text);
        create table if not exists exports(name text,rev integer,fmt text,sha text,stamp text);
        pragma user_version=1;
        """)

    def latest(self, kind, name, rev=0):
        row = self.db.execute(
            "select payload from history where kind=? and name=? and (?=0 or rev=?) order by rev desc limit 1",
            (kind, name, rev, rev),
        ).fetchone()
        return json.loads(row[0]) if row else None

    def append(self, kind, name, value, expected):
        validate(name)
        current = self.latest(kind, name)
        if (current or {}).get("rev", 0) != expected:
            raise ValueError("版本冲突，请刷新预览")
        entry = dict(value, name=name, rev=expected + 1, time=now())
        self.db.execute(
            "insert into history values(?,?,?,?)",
            (kind, name, expected + 1, encode(entry)),
        )
        return entry

    def request(self, action, body):
        raw = encode({"action": action, "body": body})
        key = digest(raw.encode())
        with self.db:
            self.db.execute(
                "insert or ignore into pending(id,body,approved) values(?,?,?)",
                (key, raw, int(not self.profile)),
            )
        return {
            "preview": body,
            "id": key,
            "approval": "本地终端执行 cn-resume approve " + self.profile + " " + key
            if self.profile
            else "仅在当前会话暂存，未外部核验",
        }

    def execute(self, key, action):
        with self.db:
            self.db.execute("begin immediate")
            row = self.db.execute(
                "select body,approved,result from pending where id=?", (key,)
            ).fetchone()
            if not row or json.loads(row[0])["action"] != action:
                raise ValueError("预览不存在")
            if row[2]:
                return json.loads(row[2])
            if not row[1]:
                raise ValueError("等待用户在本地终端确认，禁止代为批准")
            body = json.loads(row[0])["body"]
            if action == "sync":
                docs = []
                for doc in body:
                    if (
                        self.document(doc["template"], doc["track"], False)["refs"]
                        != doc["refs"]
                    ):
                        raise ValueError("事实已变化，请重新预览")
                    docs.append(self.append("draft", doc["name"], doc, doc["rev"]))
                result = {"updated": docs}
            else:
                if (
                    action == "draft"
                    and self.document(
                        body["template"], body["track"], body["submitted"]
                    )["refs"]
                    != body["refs"]
                ):
                    raise ValueError("引用已变化，请重新预览")
                result = self.append(action, body["name"], body, body["rev"])
                if action == "fact":
                    result = {"fact": result, "affected": self.affected(body["name"])}
            self.db.execute(
                "update pending set result=? where id=?", (encode(result), key)
            )
            return result

    def document(self, template, track, submitted):
        refs = {}
        for name in re.findall(r"\{\{([\w-]+)\}\}", template):
            fact = self.latest("fact", name)
            if not fact:
                raise ValueError("未知事实 " + name)
            refs[name] = {"rev": fact["rev"], "value": fact["value"]}
        doc = {
            "refs": refs,
            "template": template,
            "track": track,
            "submitted": submitted,
        }
        doc["text"] = render(doc)
        return doc

    def affected(self, name=None):
        rows = []
        for (key,) in self.db.execute(
            "select distinct name from history where kind='draft'"
        ):
            doc = self.latest("draft", key)
            if doc["submitted"]:
                continue
            changes = [
                k
                for k, v in doc["refs"].items()
                if (not name or k == name) and self.latest("fact", k)["rev"] != v["rev"]
            ]
            if changes:
                rows.append({"name": key, "rev": doc["rev"], "changed": changes})
        return rows

    def preview(self, names):
        updates = []
        for name in dict.fromkeys(names):
            old = self.latest("draft", name)
            if not old or old["submitted"]:
                raise ValueError("请选择存在的未投递草稿")
            new = self.document(old["template"], old["track"], False)
            if old["refs"] != new["refs"]:
                updates.append(dict(new, name=name, rev=old["rev"], before=old["text"]))
        if not updates:
            raise ValueError("没有待同步事实")
        return self.request("sync", updates)

    def history(self):
        return {
            "versions": [
                {
                    "kind": k,
                    "name": n,
                    "rev": v,
                    "submitted": json.loads(body).get("submitted", False),
                    "time": json.loads(body)["time"],
                }
                for k, n, v, body in self.db.execute(
                    "select * from history order by kind,name,rev"
                )
            ],
            "affected": self.affected(),
        }
