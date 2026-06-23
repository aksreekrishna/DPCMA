// SPDX-License-Identifier: MIT
pragma solidity ^0.8.19;

/**
 * @title CognitiveMemoryLedger
 * @notice Decentralized Persistent Cognitive Memory Architecture (DPCMA)
 *         On-chain immutable storage for AI agent interactions.
 *
 * Each MemoryBlock stores:
 *   - query         : the user's question
 *   - response      : the agent's answer
 *   - timestamp     : block.timestamp at the time of storage
 *   - previousHash  : keccak256 hash of the prior block's payload
 *   - currentHash   : keccak256 hash of this block's payload
 *   - blockIndex    : sequential index in the chain
 *   - agentId       : address of the AI agent that wrote the block
 *
 * @dev The contract maintains a singly-linked chain on-chain.
 *      Verification is gas-efficient via stored hashes.
 */
contract CognitiveMemoryLedger {

    // ─── Structs ─────────────────────────────────────────────────────────────

    struct MemoryBlock {
        uint256 blockIndex;
        uint256 timestamp;
        string  query;
        string  response;
        bytes32 previousHash;
        bytes32 currentHash;
        address agentId;
    }

    // ─── State ───────────────────────────────────────────────────────────────

    /// @notice All stored memory blocks, indexed from 0 (genesis)
    MemoryBlock[] public chain;

    /// @notice Owner of the ledger (deployer)
    address public owner;

    /// @notice Optional: whitelist of authorised agent addresses
    mapping(address => bool) public authorisedAgents;

    /// @notice Whether agent whitelist is enforced
    bool public whitelistEnabled;

    // ─── Events ──────────────────────────────────────────────────────────────

    event BlockAdded(
        uint256 indexed blockIndex,
        address indexed agentId,
        bytes32 currentHash,
        uint256 timestamp
    );

    event AgentAuthorised(address indexed agent);
    event AgentRevoked(address indexed agent);
    event WhitelistToggled(bool enabled);

    // ─── Errors ──────────────────────────────────────────────────────────────

    error NotOwner();
    error NotAuthorised();
    error EmptyQuery();
    error EmptyResponse();
    error BlockOutOfRange(uint256 index, uint256 length);

    // ─── Modifiers ───────────────────────────────────────────────────────────

    modifier onlyOwner() {
        if (msg.sender != owner) revert NotOwner();
        _;
    }

    modifier onlyAuthorised() {
        if (whitelistEnabled && !authorisedAgents[msg.sender] && msg.sender != owner)
            revert NotAuthorised();
        _;
    }

    // ─── Constructor ─────────────────────────────────────────────────────────

    constructor() {
        owner = msg.sender;
        authorisedAgents[msg.sender] = true;
        whitelistEnabled = false;   // open by default for FYP demo

        // Create genesis block
        bytes32 genesisHash = keccak256(
            abi.encodePacked(uint256(0), "GENESIS", "GENESIS", bytes32(0))
        );

        chain.push(MemoryBlock({
            blockIndex:   0,
            timestamp:    block.timestamp,
            query:        "GENESIS",
            response:     "GENESIS",
            previousHash: bytes32(0),
            currentHash:  genesisHash,
            agentId:      msg.sender
        }));

        emit BlockAdded(0, msg.sender, genesisHash, block.timestamp);
    }

    // ─── Core Functions ──────────────────────────────────────────────────────

    /**
     * @notice Store a new AI interaction as a linked memory block.
     * @param query    The user's question / input
     * @param response The agent's answer / output
     * @return idx     The index of the newly created block
     */
    function storeMemory(
        string calldata query,
        string calldata response
    ) external onlyAuthorised returns (uint256 idx) {

        if (bytes(query).length == 0)    revert EmptyQuery();
        if (bytes(response).length == 0) revert EmptyResponse();

        bytes32 prevHash = chain[chain.length - 1].currentHash;

        bytes32 curHash = keccak256(
            abi.encodePacked(
                chain.length,   // index
                block.timestamp,
                query,
                response,
                prevHash
            )
        );

        chain.push(MemoryBlock({
            blockIndex:   chain.length,
            timestamp:    block.timestamp,
            query:        query,
            response:     response,
            previousHash: prevHash,
            currentHash:  curHash,
            agentId:      msg.sender
        }));

        idx = chain.length - 1;

        emit BlockAdded(idx, msg.sender, curHash, block.timestamp);
    }

    // ─── Verification ─────────────────────────────────────────────────────────

    /**
     * @notice Verify the integrity of the entire chain.
     * @return valid        True if every block's hash and link is valid.
     * @return firstFail    Index of the first invalid block (-1 if none).
     */
    function verifyChain() external view returns (bool valid, int256 firstFail) {
        valid      = true;
        firstFail  = -1;

        for (uint256 i = 1; i < chain.length; i++) {
            MemoryBlock storage b = chain[i];

            // Recompute hash
            bytes32 recomputed = keccak256(
                abi.encodePacked(
                    b.blockIndex,
                    b.timestamp,
                    b.query,
                    b.response,
                    b.previousHash
                )
            );

            // Check hash integrity
            if (recomputed != b.currentHash) {
                valid     = false;
                firstFail = int256(i);
                break;
            }

            // Check chain link
            if (b.previousHash != chain[i-1].currentHash) {
                valid     = false;
                firstFail = int256(i);
                break;
            }
        }
    }

    /**
     * @notice Verify a single block at `index`.
     * @return hashValid  True if stored hash matches recomputed hash.
     * @return linkValid  True if previousHash matches prior block's hash.
     */
    function verifyBlock(uint256 index)
        external
        view
        returns (bool hashValid, bool linkValid)
    {
        if (index >= chain.length) revert BlockOutOfRange(index, chain.length);

        MemoryBlock storage b = chain[index];

        bytes32 recomputed = keccak256(
            abi.encodePacked(
                b.blockIndex,
                b.timestamp,
                b.query,
                b.response,
                b.previousHash
            )
        );

        hashValid = (recomputed == b.currentHash);
        linkValid = (index == 0)
            ? (b.previousHash == bytes32(0))
            : (b.previousHash == chain[index - 1].currentHash);
    }

    // ─── Queries ──────────────────────────────────────────────────────────────

    /**
     * @notice Retrieve a block by index.
     */
    function getBlock(uint256 index)
        external
        view
        returns (MemoryBlock memory)
    {
        if (index >= chain.length) revert BlockOutOfRange(index, chain.length);
        return chain[index];
    }

    /**
     * @notice Total number of blocks (including genesis).
     */
    function chainLength() external view returns (uint256) {
        return chain.length;
    }

    /**
     * @notice Hash of the most recent block (chain tip).
     */
    function latestHash() external view returns (bytes32) {
        return chain[chain.length - 1].currentHash;
    }

    /**
     * @notice Retrieve a page of blocks (for efficient off-chain queries).
     * @param start  Start index (inclusive)
     * @param count  Number of blocks to return
     */
    function getBlockRange(uint256 start, uint256 count)
        external
        view
        returns (MemoryBlock[] memory)
    {
        uint256 end = start + count;
        if (end > chain.length) end = chain.length;
        uint256 len = end > start ? end - start : 0;

        MemoryBlock[] memory result = new MemoryBlock[](len);
        for (uint256 i = 0; i < len; i++) {
            result[i] = chain[start + i];
        }
        return result;
    }

    // ─── Admin ────────────────────────────────────────────────────────────────

    function authoriseAgent(address agent) external onlyOwner {
        authorisedAgents[agent] = true;
        emit AgentAuthorised(agent);
    }

    function revokeAgent(address agent) external onlyOwner {
        authorisedAgents[agent] = false;
        emit AgentRevoked(agent);
    }

    function setWhitelistEnabled(bool enabled) external onlyOwner {
        whitelistEnabled = enabled;
        emit WhitelistToggled(enabled);
    }

    function transferOwnership(address newOwner) external onlyOwner {
        require(newOwner != address(0), "Zero address");
        owner = newOwner;
    }
}
