<?php
/**
 * Staat samenwerken aan? POST {v} -> {ok, aan: true}. Uit (serverschakelaar of geen zoeksleutel) geeft 503, zoals elke
 * andere aanroep. De app vraagt dit één keer bij het laden; zonder ja toont hij geen "Met klascode" en werkt hij zoals
 * zonder serverdeel. Raakt de database niet.
 */
define('WS', true);
require __DIR__ . '/lib/kern.php';

ws_begin(256);
ws_zoeksleutel();
ap_json(['ok' => true, 'aan' => true]);
