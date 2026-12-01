#pragma once

#include <Arduino.h>

// Protocolo serial JSON por línea a 115200 baudios.
// Comandos: PING, GET_STATUS.
void serialProtocolBegin();
void serialProtocolPoll();
