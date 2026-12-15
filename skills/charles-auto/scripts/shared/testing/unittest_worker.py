"""从同一次 unittest 发现和执行中取得原生事件。
创建日期：2026-12-14
修改日期：2026-12-14
"""

import json
import os
import sys
import unittest


def emit(kind, identity=""):
    print(json.dumps([kind, identity]), file=sys.__stdout__, flush=True)


class Result(unittest.TestResult):
    def startTest(self, test):
        super().startTest(test)
        emit("start", test.id())

    def addSuccess(self, test):
        emit("pass", test.id())

    def addFailure(self, test, err):
        super().addFailure(test, err)
        emit("failure", test.id())

    def addError(self, test, err):
        super().addError(test, err)
        emit("error", test.id())

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        emit("skip", test.id())

    def addExpectedFailure(self, test, err):
        super().addExpectedFailure(test, err)
        emit("expectedFailure", test.id())

    def addUnexpectedSuccess(self, test):
        super().addUnexpectedSuccess(test)
        emit("unexpectedSuccess", test.id())

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        emit("parameter", subtest.id())
        emit(
            "pass"
            if err is None
            else "failure"
            if issubclass(err[0], test.failureException)
            else "error",
            subtest.id(),
        )


def discover(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            discover(item)
        else:
            emit("found", item.id())


if __name__ == "__main__":
    sys.stdout = sys.stderr
    sys.path.insert(0, os.getcwd())
    suite = unittest.TestLoader().discover(sys.argv[1])
    discover(suite)
    result = Result()
    suite.run(result)
    emit("end")
    sys.exit(0 if result.wasSuccessful() else 1)
