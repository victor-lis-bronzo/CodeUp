<?php

// error_reporting(0); // Remova durante debug

header("Access-Control-Allow-Origin: *");
header("Access-Control-Allow-Methods: GET, POST, OPTIONS");
header("Access-Control-Allow-Headers: Content-Type");

const RUNNER_SOCKET = 'unix:///run/runner/runner.sock';
const RUNNER_TIMEOUT_SECONDS = 60; // Inclui a espera quando há várias submissões.

// Os limites ficam em runner/server.py.
const LIMIT_MESSAGES = [
    'timeout' => 'Tempo limite excedido.',
    'memory' => 'Limite de memória excedido.',
    'output' => 'Limite de saída excedido.',
];

// Executa o código no contêiner isolado (runner/). Retorna null se ele não responder.
function runInSandbox(string $code, string $input): ?object
{
    $socket = @stream_socket_client(RUNNER_SOCKET, $errno, $message, 5);
    if ($socket === false) {
        return null;
    }

    stream_set_timeout($socket, RUNNER_TIMEOUT_SECONDS);
    $request = json_encode(
        ['code' => $code, 'input' => $input],
        JSON_INVALID_UTF8_SUBSTITUTE
    );
    fwrite($socket, $request . "\n");
    $response = stream_get_contents($socket);
    fclose($socket);

    return json_decode($response ?: 'null');
}

if (!isset($_GET['runId'])) {
    http_response_code(400);
    echo json_encode(['approved' => false, 'error' => 'runId não fornecido.']);
    exit;
}

$runId = $_GET['runId'];
$apiBaseUrl = getenv('API_BASE_URL') . '/';
// $apiBaseUrl = 'http://localhost:3030/'; // Defina o URL base da API aqui
// echo "API Base URL: " . $apiBaseUrl . "</br>";

if (!$apiBaseUrl) {
    http_response_code(500);
    echo json_encode(['approved' => false, 'error' => 'Variável de ambiente API_BASE_URL não definida.']);
    exit;
}

$apiUrl = $apiBaseUrl . "run/" . urlencode($runId);
// echo "API URL: " . $apiUrl . "</br>";
$jsonData = @file_get_contents($apiUrl);

// echo "JSON Data: " . $jsonData . "</br>";

if ($jsonData === false) {
    http_response_code(500);
    exit;
}

// echo "JSON Data: " . $jsonData . "</br>";

$data = json_decode($jsonData);
$userCodeUrl = $data->fileUrl;
$userCode = @file_get_contents($userCodeUrl);

if ($userCode === false) {
    http_response_code(500);
    echo json_encode(['approved' => false, 'error' => 'Falha ao baixar código. URL: ' . $userCodeUrl]);
    exit;
}

$testCases = $data->challenge->testCases;
$receivedOutputs = [];
$allTestsPassed = false;
$error = null;

foreach ($testCases as $index => $testCase) {
    $input = $testCase->input;
    $expectedOutput = $testCase->expectedOutput;

    $result = runInSandbox($userCode, $input);

    if ($result === null) {
        http_response_code(503);
        header('Content-Type: application/json');
        echo json_encode([
            'approved' => false,
            'runId' => (int)$runId,
            'error' => 'O ambiente de execução não está disponível. Tente novamente.',
        ]);
        exit;
    }

    $output = $result->stdout;

    // Passou de um limite: reprova mesmo que a saída parcial esteja correta.
    if (isset(LIMIT_MESSAGES[$result->status])) {
        $error = LIMIT_MESSAGES[$result->status];
        $allTestsPassed = false;
        break;
    }

    if (!empty($result->stderr)) {
        $error = $result->stderr;
    } elseif (trim($output) === '') {
        $error = "Nenhuma saída produzida pelo script Python.";
    }

    $canonical_output = trim(preg_replace('/\s+/', ' ', $output));
    $temp_expected = str_replace('\\n', ' ', $expectedOutput);
    $canonical_expected = trim(preg_replace('/\s+/', ' ', $temp_expected));

    $receivedOutputs[] = $canonical_output;

    if (strcasecmp($canonical_output, $canonical_expected) !== 0) {
        $allTestsPassed = false;
        break;
    }
    $allTestsPassed = true;
}

header('Content-Type: application/json');
echo json_encode([
    'approved' => $allTestsPassed,
    'runId' => (int)$runId,
    'testCasesResults' => $receivedOutputs,
    'error' => $error ? $error : null,
]);
