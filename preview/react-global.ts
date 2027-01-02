// What @decky/ui's tree helpers look for as they load. Steam's newer React keeps its hooks here; shell.tsx puts the whole React in place afterwards.
import * as React from "react";
(window as any).SP_REACT = { ...React, __CLIENT_INTERNALS_DO_NOT_USE_OR_WARN_USERS_THEY_CANNOT_UPGRADE: { hooks: { useEffect: React.useEffect } } };
