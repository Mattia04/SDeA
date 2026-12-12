# Runs PROGRAM and passes only if it exits abnormally and stderr contains EXPECT.
# Used for tests whose correct behaviour is to stop the program (CTest's WILL_FAIL
# does not accept a crash/abort as an expected failure).
execute_process(COMMAND "${PROGRAM}" RESULT_VARIABLE result ERROR_VARIABLE err)
if(result EQUAL 0)
	message(FATAL_ERROR "expected ${PROGRAM} to abort, but it exited with 0")
endif()
string(FIND "${err}" "${EXPECT}" pos)
if(pos EQUAL -1)
	message(FATAL_ERROR "stderr does not contain '${EXPECT}':\n${err}")
endif()
message(STATUS "aborted as expected: ${err}")
